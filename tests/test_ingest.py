"""Tests for ingestion: CIK lookup, polite client, frozen snapshot, checksums, raw_facts."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import httpx
import pytest

from footnote.ingest import (
    SnapshotError,
    connect,
    download_snapshot,
    iter_facts,
    load_raw_facts,
    parse_companyfacts,
    resolve_ciks,
    snapshot_file,
    verify_checksums,
    write_checksums,
)
from footnote.sec import MissingUserAgentError, SecClient

FIXTURES = Path(__file__).parent / "fixtures"
V1 = FIXTURES / "companyfacts_synthetic_v1.json"
V2 = FIXTURES / "companyfacts_synthetic_v2.json"
UA = "footnote-tests test@example.com"


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(handler, clock: FakeClock | None = None, **kw) -> SecClient:
    clock = clock or FakeClock()
    return SecClient(
        UA,
        transport=httpx.MockTransport(handler),
        sleep=clock.sleep,
        clock=clock.clock,
        **kw,
    )


# ------------------------------------------------------------- CIK lookup


def test_resolve_ciks_maps_tickers_case_insensitively():
    doc = {
        "0": {"cik_str": 111, "ticker": "AAA", "title": "A Inc"},
        "1": {"cik_str": 222, "ticker": "BBB", "title": "B Inc"},
    }
    assert resolve_ciks(doc, ["aaa", "BBB"]) == {"AAA": 111, "BBB": 222}


def test_resolve_ciks_fails_loudly_on_missing_ticker():
    with pytest.raises(KeyError, match="ZZZ"):
        resolve_ciks({"0": {"cik_str": 1, "ticker": "AAA", "title": "A"}}, ["ZZZ"])


# ------------------------------------------------------------- SEC client


def test_client_requires_user_agent_with_contact():
    with pytest.raises(MissingUserAgentError):
        SecClient("no contact here")


def test_client_sends_user_agent_and_spaces_requests():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["User-Agent"])
        return httpx.Response(200, content=b"{}")

    clock = FakeClock()
    client = make_client(handler, clock, min_seconds_between_requests=0.25)
    client.get_bytes("https://example.test/a")
    client.get_bytes("https://example.test/b")
    assert seen == [UA, UA]
    assert clock.sleeps == [0.25]  # second request waited for the minimum interval


def test_client_retries_rate_limit_then_succeeds():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return httpx.Response(200, content=b"ok")

    clock = FakeClock()
    assert make_client(handler, clock).get_bytes("https://example.test/") == b"ok"
    assert calls["n"] == 3
    assert clock.sleeps.count(2.0) == 2


def test_client_gives_up_after_max_retries():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(httpx.HTTPStatusError):
        make_client(handler, max_retries=2).get_bytes("https://example.test/")


def test_client_does_not_retry_client_errors():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(404)

    with pytest.raises(httpx.HTTPStatusError):
        make_client(handler).get_bytes("https://example.test/")
    assert calls["n"] == 1


# ------------------------------------------------------------- snapshot and checksums


def _serve_fixture(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=V1.read_bytes())


def test_download_writes_snapshot_and_refuses_to_overwrite(tmp_path):
    client = make_client(_serve_fixture)
    url = "https://example.test/CIK{cik:010d}.json"
    files = download_snapshot(client, [1], tmp_path / "raw", "2026-11-28", url)
    assert files == [snapshot_file(tmp_path / "raw", "2026-11-28", 1)]
    assert files[0].read_bytes() == V1.read_bytes()
    with pytest.raises(SnapshotError, match="frozen"):
        download_snapshot(client, [1], tmp_path / "raw", "2026-11-28", url)


def test_download_rejects_non_json_body(tmp_path):
    client = make_client(lambda r: httpx.Response(200, content=b"<html>blocked</html>"))
    with pytest.raises(json.JSONDecodeError):
        download_snapshot(client, [1], tmp_path, "2026-11-28", "https://example.test/{cik}")
    assert not snapshot_file(tmp_path, "2026-11-28", 1).exists()


def test_checksums_round_trip_and_detect_tampering(tmp_path):
    f = tmp_path / "data" / "a.json"
    f.parent.mkdir()
    shutil.copy(V1, f)
    checksums = tmp_path / "data" / "checksums.sha256"
    write_checksums([f], checksums, root=tmp_path)
    entries = verify_checksums(checksums, root=tmp_path)
    assert list(entries) == ["data/a.json"]
    assert len(entries["data/a.json"]) == 64
    f.write_bytes(f.read_bytes() + b" ")
    with pytest.raises(SnapshotError, match="changed"):
        verify_checksums(checksums, root=tmp_path)


def test_checksums_refuse_to_rerecord_a_frozen_file(tmp_path):
    f = tmp_path / "a.json"
    shutil.copy(V1, f)
    checksums = tmp_path / "checksums.sha256"
    write_checksums([f], checksums, root=tmp_path)
    with pytest.raises(SnapshotError, match="frozen"):
        write_checksums([f], checksums, root=tmp_path)


def test_checksums_detect_missing_file(tmp_path):
    f = tmp_path / "a.json"
    shutil.copy(V1, f)
    checksums = tmp_path / "checksums.sha256"
    write_checksums([f], checksums, root=tmp_path)
    f.unlink()
    with pytest.raises(SnapshotError, match="missing"):
        verify_checksums(checksums, root=tmp_path)


# ------------------------------------------------------------- raw_facts


def test_iter_facts_flattens_every_fact_untouched():
    rows = list(iter_facts(parse_companyfacts(V1.read_bytes())))
    assert len(rows) == 4
    eps = next(r for r in rows if r["tag"] == "EarningsPerShareBasic")
    assert eps["val_text"] == "0.1234567"  # exact, no float rounding
    assert eps["frame"] is None
    instant = next(r for r in rows if r["taxonomy"] == "dei")
    assert instant["period_start"] is None


def test_load_keeps_raw_values_exact(tmp_path):
    con = connect(tmp_path / "t.duckdb")
    load_raw_facts(con, V1, root=FIXTURES)
    val_text = con.execute(
        "SELECT val_text FROM raw_facts WHERE tag = 'EarningsPerShareBasic'"
    ).fetchone()[0]
    assert val_text == "0.1234567"
    revenue = con.execute(
        "SELECT val FROM raw_facts WHERE tag = 'Revenues' AND frame = 'CY2025Q1'"
    ).fetchone()[0]
    assert int(revenue) == 1234567


def test_loading_the_same_file_twice_changes_nothing(tmp_path):
    con = connect(tmp_path / "t.duckdb")
    first = load_raw_facts(con, V1, root=FIXTURES)
    second = load_raw_facts(con, V1, root=FIXTURES)
    assert first.rows_inserted == 4
    assert second.rows_inserted == 0
    assert second.skipped_accessions == 2
    assert con.execute("SELECT count(*) FROM raw_facts").fetchone()[0] == 4


def test_incremental_load_adds_only_new_accessions(tmp_path):
    con = connect(tmp_path / "t.duckdb")
    load_raw_facts(con, V1, root=FIXTURES)
    result = load_raw_facts(con, V2, root=FIXTURES)
    assert result.new_accessions == 1
    assert result.rows_inserted == 2  # the Q2 discrete fact and the Q2 year-to-date fact
    assert result.skipped_accessions == 2
    assert con.execute("SELECT count(*) FROM raw_facts").fetchone()[0] == 6


def test_raw_facts_records_source_file_and_hash(tmp_path):
    con = connect(tmp_path / "t.duckdb")
    load_raw_facts(con, V1, root=FIXTURES)
    sources = con.execute("SELECT DISTINCT source_file, source_sha256 FROM raw_facts").fetchall()
    assert len(sources) == 1
    assert sources[0][0] == "companyfacts_synthetic_v1.json"
    assert len(sources[0][1]) == 64


def test_user_agent_from_env_rejects_placeholder(monkeypatch):
    from footnote import sec

    monkeypatch.setattr(sec, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("SEC_USER_AGENT", "your-project-name your-email@example.com")
    with pytest.raises(MissingUserAgentError):
        sec.user_agent_from_env()
    monkeypatch.delenv("SEC_USER_AGENT")
    with pytest.raises(MissingUserAgentError):
        sec.user_agent_from_env()
