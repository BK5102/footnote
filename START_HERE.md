# START HERE

footnote checks whether an AI analyst agent notices when two fintech companies' numbers are not comparable, even when every number is cited correctly. Read `README.md` for the question, the design and its limits.

**Current state (2026-11-28):** day 1 of 7. The ingestion code and tests work. The SEC data snapshot has not been downloaded yet, and there are no agent runs or results. See `CHANGELOG.md` for details.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Git. Python 3.12 is installed by uv if missing.

```
git clone https://github.com/BK5102/footnote.git
cd footnote
uv sync
uv run pytest -q          # offline tests, no keys needed
```

## Get the data

The SEC asks automated clients to identify themselves with a name and contact email.

1. Copy `.env.example` to `.env` (gitignored).
2. Set `SEC_USER_AGENT` in `.env` to your own project name and email. The placeholder is refused.
3. Run, in order:

```
uv run footnote ciks        # look up the five companies' CIKs
uv run footnote download    # take the frozen snapshot (needs snapshot.freeze_date and CIKs in configs/default.yaml)
uv run footnote verify      # check the files against data/checksums.sha256
uv run footnote load        # load them into data/footnote.duckdb (table raw_facts)
```

A download on a different date gives different files. Compare your checksums with `data/checksums.sha256` to see whether you have the same snapshot as the published results.

## Where to read next

| File | What it is |
|---|---|
| `README.md` | The question, why it matters, the design table, threats to validity, the risk register |
| `PLAN.md` | What gets built, and the day plan with status |
| `docs/decisions.md` | Every design decision with pros, cons, alternatives and limits |
| `docs/sources.md` | Every cited claim and how it was verified |
| `CHANGELOG.md` | What was done, by date |
