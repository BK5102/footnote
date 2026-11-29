"""SEC company-facts ingestion: CIK lookup, frozen snapshot, checksums, raw_facts.

raw_facts keeps every fact exactly as the SEC gave it (D4). The original JSON number is
kept as text in val_text; val is a DECIMAL copy for convenience. Loads skip any accession
number already stored for that company, so loading twice changes nothing (D5).
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from footnote.config import ROOT
from footnote.sec import SecClient

RAW_FACTS_DDL = """
CREATE TABLE IF NOT EXISTS raw_facts (
    cik            INTEGER       NOT NULL,
    entity_name    VARCHAR,
    taxonomy       VARCHAR       NOT NULL,
    tag            VARCHAR       NOT NULL,
    unit           VARCHAR       NOT NULL,
    period_start   DATE,
    period_end     DATE          NOT NULL,
    val_text       VARCHAR       NOT NULL,
    val            DECIMAL(38,6) NOT NULL,
    accn           VARCHAR       NOT NULL,
    fy             INTEGER,
    fp             VARCHAR,
    form           VARCHAR,
    filed          DATE,
    frame          VARCHAR,
    source_file    VARCHAR       NOT NULL,
    source_sha256  VARCHAR       NOT NULL,
    loaded_at      TIMESTAMP     NOT NULL
)
"""

_COLUMNS = {
    "cik": "INTEGER",
    "entity_name": "VARCHAR",
    "taxonomy": "VARCHAR",
    "tag": "VARCHAR",
    "unit": "VARCHAR",
    "period_start": "DATE",
    "period_end": "DATE",
    "val_text": "VARCHAR",
    "accn": "VARCHAR",
    "fy": "INTEGER",
    "fp": "VARCHAR",
    "form": "VARCHAR",
    "filed": "DATE",
    "frame": "VARCHAR",
}


class SnapshotError(RuntimeError):
    """Raised when the frozen snapshot is missing, changed, or would be overwritten."""


# ---------------------------------------------------------------- CIK lookup


def resolve_ciks(tickers_doc: dict[str, Any], tickers: Iterable[str]) -> dict[str, int]:
    """Map tickers to CIKs using SEC's company_tickers.json structure."""
    by_ticker = {row["ticker"].upper(): int(row["cik_str"]) for row in tickers_doc.values()}
    out: dict[str, int] = {}
    missing = []
    for t in tickers:
        if t.upper() in by_ticker:
            out[t.upper()] = by_ticker[t.upper()]
        else:
            missing.append(t)
    if missing:
        raise KeyError(f"Tickers not found in SEC ticker file: {missing}")
    return out


# ---------------------------------------------------------------- snapshot


def snapshot_file(raw_dir: Path, freeze_date: str, cik: int) -> Path:
    return raw_dir / freeze_date / "companyfacts" / f"CIK{cik:010d}.json"


def download_snapshot(
    client: SecClient,
    ciks: Iterable[int],
    raw_dir: Path,
    freeze_date: str,
    url_template: str,
) -> list[Path]:
    """Download company-facts JSON for each CIK into a dated snapshot folder.

    Refuses to overwrite an existing file: a snapshot, once taken, is frozen (D3).
    """
    targets = [(cik, snapshot_file(raw_dir, freeze_date, cik)) for cik in ciks]
    existing = [p for _, p in targets if p.exists()]
    if existing:
        raise SnapshotError(f"Snapshot files already exist and are frozen: {existing}")
    written = []
    for cik, path in targets:
        body = client.get_bytes(url_template.format(cik=cik))
        json.loads(body)  # fail loudly on a non-JSON body before writing anything
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        written.append(path)
    return written


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def write_checksums(files: Iterable[Path], checksums_file: Path, root: Path = ROOT) -> None:
    """Write 'sha256  relative/path' lines, sorted, merged with any existing entries."""
    entries = read_checksums(checksums_file) if checksums_file.exists() else {}
    for f in files:
        rel = _rel(f, root)
        if rel in entries:
            raise SnapshotError(f"Checksum already recorded for {rel}; snapshots are frozen.")
        entries[rel] = sha256_file(f)
    checksums_file.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{digest}  {rel}" for rel, digest in sorted(entries.items())]
    checksums_file.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def read_checksums(checksums_file: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in checksums_file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split(maxsplit=1)
            entries[rel.strip()] = digest
    return entries


def verify_checksums(checksums_file: Path, root: Path = ROOT) -> dict[str, str]:
    """Check every recorded file exists and matches its hash. Raises on any mismatch."""
    entries = read_checksums(checksums_file)
    problems = []
    for rel, digest in entries.items():
        path = root / rel
        if not path.exists():
            problems.append(f"missing: {rel}")
        elif sha256_file(path) != digest:
            problems.append(f"changed: {rel}")
    if problems:
        raise SnapshotError("Snapshot does not match its checksums: " + "; ".join(problems))
    return entries


# ---------------------------------------------------------------- raw_facts


def parse_companyfacts(body: bytes) -> dict[str, Any]:
    """Parse company-facts JSON keeping decimals exact (no float rounding)."""
    return json.loads(body, parse_float=Decimal)


def iter_facts(doc: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Flatten company-facts JSON into one dict per reported fact, untouched."""
    cik = int(doc["cik"])
    entity = doc.get("entityName")
    for taxonomy, tags in doc.get("facts", {}).items():
        for tag, tag_body in tags.items():
            for unit, facts in tag_body.get("units", {}).items():
                for f in facts:
                    yield {
                        "cik": cik,
                        "entity_name": entity,
                        "taxonomy": taxonomy,
                        "tag": tag,
                        "unit": unit,
                        "period_start": f.get("start"),
                        "period_end": f["end"],
                        "val_text": str(f["val"]),
                        "accn": f["accn"],
                        "fy": f.get("fy"),
                        "fp": f.get("fp"),
                        "form": f.get("form"),
                        "filed": f.get("filed"),
                        "frame": f.get("frame"),
                    }


@dataclass(frozen=True)
class LoadResult:
    source_file: str
    facts_in_file: int
    rows_inserted: int
    new_accessions: int
    skipped_accessions: int


def connect(db_path: Path) -> duckdb.DuckDBPyConnection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(RAW_FACTS_DDL)
    return con


def load_raw_facts(con: duckdb.DuckDBPyConnection, path: Path, root: Path = ROOT) -> LoadResult:
    """Load one company-facts file into raw_facts, skipping accessions already stored."""
    con.execute(RAW_FACTS_DDL)
    body = path.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    doc = parse_companyfacts(body)
    cik = int(doc["cik"])
    rows = list(iter_facts(doc))

    known = {
        r[0]
        for r in con.execute("SELECT DISTINCT accn FROM raw_facts WHERE cik = ?", [cik]).fetchall()
    }
    file_accessions = {r["accn"] for r in rows}
    new_rows = [r for r in rows if r["accn"] not in known]
    source = _rel(path, root) if path.resolve().is_relative_to(root.resolve()) else str(path)

    if new_rows:
        loaded_at = datetime.now(UTC).replace(tzinfo=None)
        fd, tmp = tempfile.mkstemp(suffix=".ndjson")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as out:
                for r in new_rows:
                    out.write(json.dumps(r) + "\n")
            cols = ", ".join(f"'{k}': '{v}'" for k, v in _COLUMNS.items())
            tmp_sql = Path(tmp).as_posix().replace("'", "''")
            con.execute(
                f"""
                INSERT INTO raw_facts
                SELECT cik, entity_name, taxonomy, tag, unit, period_start, period_end,
                       val_text,
                       COALESCE(TRY_CAST(val_text AS DECIMAL(38,6)),
                                CAST(CAST(val_text AS DOUBLE) AS DECIMAL(38,6))),
                       accn, fy, fp, form, filed,
                       frame, ?, ?, ?
                FROM read_json('{tmp_sql}', format='newline_delimited', columns={{{cols}}})
                """,
                [source, digest, loaded_at],
            )
        finally:
            os.remove(tmp)

    return LoadResult(
        source_file=source,
        facts_in_file=len(rows),
        rows_inserted=len(new_rows),
        new_accessions=len(file_accessions - known),
        skipped_accessions=len(file_accessions & known),
    )
