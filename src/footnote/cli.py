"""Command line entry point: `uv run footnote <command>`."""

from __future__ import annotations

import argparse
import json
import sys

from footnote.config import DEFAULT_CONFIG, load_config, repo_path
from footnote.ingest import (
    connect,
    download_snapshot,
    load_raw_facts,
    resolve_ciks,
    verify_checksums,
    write_checksums,
)
from footnote.sec import SecClient, user_agent_from_env


def _client(cfg: dict) -> SecClient:
    sec = cfg["sec"]
    return SecClient(
        user_agent_from_env(),
        min_seconds_between_requests=sec["min_seconds_between_requests"],
        max_retries=sec["max_retries"],
        timeout_seconds=sec["timeout_seconds"],
    )


def cmd_ciks(cfg: dict, args: argparse.Namespace) -> int:
    """Look up CIKs from SEC's ticker file and print them for the config."""
    tickers = [c["ticker"] for c in cfg["companies"]]
    with _client(cfg) as client:
        doc = json.loads(client.get_bytes(cfg["sec"]["tickers_url"]))
    for ticker, cik in resolve_ciks(doc, tickers).items():
        title = next(r["title"] for r in doc.values() if r["ticker"].upper() == ticker)
        print(f"{ticker}\t{cik}\t{title}")
    return 0


def _ciks(cfg: dict) -> list[int]:
    ciks = [c["cik"] for c in cfg["companies"]]
    if any(c is None for c in ciks):
        sys.exit("CIKs are not set in the config. Run `footnote ciks` and record them first.")
    return [int(c) for c in ciks]


def _freeze_date(cfg: dict) -> str:
    date = cfg["snapshot"]["freeze_date"]
    if not date:
        sys.exit("snapshot.freeze_date is not set in the config.")
    return str(date)


def cmd_download(cfg: dict, args: argparse.Namespace) -> int:
    """Download the frozen company-facts snapshot and record its checksums."""
    raw_dir = repo_path(cfg["snapshot"]["raw_dir"])
    with _client(cfg) as client:
        files = download_snapshot(
            client, _ciks(cfg), raw_dir, _freeze_date(cfg), cfg["sec"]["companyfacts_url"]
        )
    write_checksums(files, repo_path(cfg["snapshot"]["checksums_file"]))
    for f in files:
        print(f"wrote {f.relative_to(repo_path('.'))} ({f.stat().st_size:,} bytes)")
    return 0


def cmd_verify(cfg: dict, args: argparse.Namespace) -> int:
    entries = verify_checksums(repo_path(cfg["snapshot"]["checksums_file"]))
    print(f"ok: {len(entries)} snapshot files match their checksums")
    return 0


def cmd_load(cfg: dict, args: argparse.Namespace) -> int:
    """Verify the snapshot, then load it into raw_facts (skips known accessions)."""
    entries = verify_checksums(repo_path(cfg["snapshot"]["checksums_file"]))
    con = connect(repo_path(cfg["database"]["path"]))
    try:
        for rel in sorted(entries):
            r = load_raw_facts(con, repo_path(rel))
            print(
                f"{r.source_file}: {r.facts_in_file:,} facts, {r.rows_inserted:,} inserted, "
                f"{r.new_accessions} new accessions, {r.skipped_accessions} already stored"
            )
        total = con.execute("SELECT count(*) FROM raw_facts").fetchone()[0]
        print(f"raw_facts now has {total:,} rows")
    finally:
        con.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="footnote")
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fn, help_ in [
        ("ciks", cmd_ciks, "look up CIKs from SEC's ticker file"),
        ("download", cmd_download, "download the frozen snapshot and record checksums"),
        ("verify", cmd_verify, "check the snapshot against its checksums"),
        ("load", cmd_load, "load the snapshot into raw_facts"),
    ]:
        sub.add_parser(name, help=help_).set_defaults(fn=fn)
    args = parser.parse_args(argv)
    return args.fn(load_config(args.config), args)


if __name__ == "__main__":
    raise SystemExit(main())
