# Changelog

What was done, by date. Newest at the top. Decisions (Dn) are in `docs/decisions.md`, risks (Ln) in the README register.

## 2026-11-28

### Day 1: sources, scaffold, ingestion (in progress)

Done:
- **Sources verified (D31).** Every claim from the kickoff notes was checked against its source; the log with quotes is `docs/sources.md`.
  - The premise holds: NumTrace audits provenance within single filings, and Fin-RATE scores correctness but not whether a comparison was valid.
  - The Vals AI figure (69.47%) was contradicted by the leaderboard (64.37% top score on 4 Jun 2026) and dropped.
  - Fin-RATE's wording and one attribution in FinVerBench were corrected.
  - Three claims (Macabacus, DISE dates, SEC staff on custom tags) are confirmed through secondary sources only.
  - The README's "Why it matters" and "Related work" now use only verified wording.
- **Scaffold (D30).**
  - `pyproject.toml` with uv, ruff, pytest and Cleanroom v0.2 from the Tells repo (D29).
  - `.env.example`, `.gitignore`, `configs/default.yaml`, `data/README.md`.
  - GitHub Actions CI on Python 3.12 with no network calls. CI passed on commit `9fd89f4`.
- **Ingestion (D2 to D5, D44).**
  - A polite SEC client: refuses to run without a contact User-Agent and refuses the `.env.example` placeholder; at most 4 requests per second; retries on 429 and 5xx.
  - Commands: `footnote ciks`, `download`, `verify`, `load`.
  - The snapshot is checked to be JSON before it is written, is never overwritten, and its checksums cannot be recorded twice.
  - `raw_facts` keeps every fact with its exact original value as text, and records the source file and its hash. Loads skip accessions already stored.
- **Tests.** 18 offline tests on synthetic fixtures. They cover the CIK lookup, User-Agent rules, request spacing, retries, the frozen snapshot, checksum tampering, exact values, double loads and incremental loads.
- **New risk:** L28 (synthetic fixtures may differ from real files).

Left for day 1:
- The owner sets `SEC_USER_AGENT` in `.env` (blocking).
- Look up and record the five CIKs and the date checked.
- Set the freeze date.
- Download and checksum the snapshot, then load `raw_facts`.
- Add a trimmed real fixture.
- Note what the real data shows about segment facts, discrete Q4 values and frames.

### Day 0: plan and decisions

- Wrote `PROMPT.md` (the kickoff prompt verbatim, how it was interpreted, reusable working prompts), `PLAN.md`, `CLAUDE.md`, `README.md` and `docs/decisions.md`.
- **D1 to D32:** the design. Scope, data source, storage, cleaning, comparability table, questions, agents, sandboxed tools, scoring, statistics, sealing, tooling.
- **D33 to D37:** the circularity safeguards.
  - H2 is framed as a knowledge-layer claim, with a fixed reporting order.
  - The table is frozen before the questions are written, and labels come from filings only.
  - One trap category is held out of the table (34 questions and a descriptive H3).
  - A blind second labeler, and threshold sensitivity reruns.
- **D38 to D40:**
  - An open-weight model and a mechanical re-derivation replace the human labeler.
  - Sealed test files stay out of git until the sealed run.
  - Private notes stay out of the repo.
- **D41 to D43:**
  - Fragility counts (how many wrong labels would overturn each conclusion).
  - Label confidence tiers set by rule before sealing.
  - Expert review as the last option, on set triggers only.
- Risk register L1 to L27.
- **Checkpoint 0:** the owner approved the plan.
