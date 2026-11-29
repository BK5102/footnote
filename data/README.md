# data/

Everything here is gitignored except this file and `checksums.sha256`.

- `raw/<freeze_date>/companyfacts/CIK##########.json`: the frozen SEC company-facts snapshot, byte for byte as downloaded (D3). Never edited, never re-downloaded.
- `checksums.sha256`: the SHA-256 of every snapshot file. `uv run footnote verify` checks the files against it.
- `footnote.duckdb`: the database (`raw_facts`, later `clean_quarterly`). Rebuilt from the snapshot with `uv run footnote load`.

To rebuild from scratch: set `SEC_USER_AGENT` in `.env`, then `uv run footnote download`, then `uv run footnote load`. A fresh download on a later date gives different files; the checksums show whether you have the same snapshot.
