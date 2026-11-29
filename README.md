# footnote

Does an AI analyst notice when two fintech numbers are not comparable? footnote tests LLM agents on peer comparisons built from SEC XBRL data, where every figure can be cited correctly and the comparison can still be wrong.

**Status (2026-11-28): day 1 of 7, mostly done.** Sources are verified (`docs/sources.md`). The SEC ingestion code, tests and CI are built. The data snapshot is not downloaded yet. No agent runs, no results. Progress log: `CHANGELOG.md`. To run it yourself: `START_HERE.md`.

## The question

When an AI analyst agent compares fintech companies using SEC data, how often is the comparison wrong even though every number is cited correctly?

We call this **right number, wrong comparison (RNWC)**: every figure matches the filing, but the companies define, present or time the metric differently, and the agent does not say so. It is like comparing two runners' times when one ran a 5K and the other a 10K. Both stopwatches are right. The race was not the same.

**Example (unverified, to be checked against Block's filing):** Block reports bitcoin revenue as the full sale amount of bitcoin sold to customers. In one recent quarter that was about 1.9 billion dollars of revenue for about 72 million dollars of gross profit. A revenue-growth comparison of Block against Affirm can cite every number correctly and still mean nothing.

## Why it matters

Claims below were checked against their sources on 2026-11-28. The log, with quotes and statuses, is in `docs/sources.md`.

- **Cross-entity analysis is a weak spot for LLMs.** Fin-RATE reports "accuracy dropping by 18.60% and 14.35% as tasks shift from single-document reasoning to longitudinal and cross-entity analysis". For finance-tuned open-source models, correct rates drop "from 23.91% in DR-QA to just 1.27% in EC-QA" (enterprise comparison). Fin-RATE scores those answers for correctness against reference answers. It does not score whether a comparison was valid to make. ([arXiv 2602.07294](https://arxiv.org/abs/2602.07294))
- **Number provenance is audited within a filing, not across companies.** NumTrace checks whether each cited number has the right entity, concept, period, unit and scope. It finds that "RNWA errors make up 67.5-81.8% of each agent's failing claims", where RNWA means right number, wrong account. By its own statement it "covers 30 large U.S. issuers, 30 selected 13F managers, English filings and one frozen snapshot", and it does not test whether two correctly sourced numbers from different companies can be compared. footnote extends "right number, wrong account" to "right number, wrong comparison". ([arXiv 2610.34887](https://arxiv.org/abs/2610.34887))
- **Free tools assume comparability.** EdgarTools, an MIT-licensed library for SEC data, says its rows are "standardized across filers, so 'Total Revenue' means the same thing for a bank and a chipmaker". That is the assumption this project tests. ([github.com/dgunning/edgartools](https://github.com/dgunning/edgartools))
- **The tags themselves differ.** SEC staff found that "comparability among filings is unnecessarily impaired when filers extend the taxonomy inappropriately" with custom XBRL tags. ([SEC staff assessment, 2016](https://www.sec.gov/structureddata/reportspubs/osd_assessment_custom-axis-tags.html))
- **Errors reach people.** In a Macabacus survey of its users released 10 September 2026, 62% believed an AI-generated error had reached a client or internal decision-maker in the past 12 months. The sample is self-selected, and the primary report was not read.
- **Comparability has measurable value.** De Franco, Kothari and Verdi (2011) build a comparability measure that is positively related to analyst following and forecast accuracy. ("The Benefits of Financial Statement Comparability", *Journal of Accounting Research* 49(4): 895 to 931)

## Result

None yet. The test set will be scored exactly once, after the scorer and the questions are locked. Development runs are never reported as results.

## Limits on the first screen

- **Small and descriptive.** About 26 test questions: about 15 traps the table covers, 4 it deliberately leaves out, and 7 controls. Results describe this set; they are not significance tests.
- **One person's judgment.** The same person writes the comparability table and the answer key. Several safeguards measure how much that matters instead of hiding it (see "Threat to validity: circularity" below). The second labeler is an open-weight model, not a human expert. Asking a professor or other outside expert is the last option, used only for specific labels the automated checks cannot settle (D43).
- **Likely an underestimate.** The answer format has a "comparable" field, which nudges both agents to think about comparability, so real unprompted error rates are probably higher.
- **One model, five companies, eight quarters, one frozen snapshot.**

The full register of risks and limits is below.

---

## How it works

1. **Data.** Download SEC company-facts JSON for SoFi, Affirm, Upstart, Block and PayPal. Freeze it with checksums. Load it untouched into `raw_facts`, then build `clean_quarterly` (one value per company, metric and quarter, with fiscal and calendar labels side by side) in DuckDB. Data checks stop the build on anything odd.
2. **Comparability table.** One entry per company, every field citing the filing: revenue basis, presentation, fiscal year end, revenue components, non-operating items. It is frozen before any question is written. One trap category, drawn at random, is kept out of the version the agent sees.
3. **Questions.** 34 owner-approved questions in plain analyst wording: about 20 traps the table covers, 4 in the held-out category, and 10 controls. Every label cites the filing, not the table. An open-weight model from a different family labels them blind, and a script re-derives every label from the recorded figures. Test questions and answers stay out of the public repo until the sealed run; only their hashes are committed.
4. **Contestants.** A baseline agent with SQL and fact lookup. A footnote agent with the same tools plus the table, which it must consult. Three free rule-based references: a table rule, always flag, never flag.
5. **Scoring.** Plain code, no LLM judge: values against the data, the comparable flag and trap categories against the answer key. Each conclusion is reported with how many wrong labels it would take to overturn it, and again on the clear-cut questions alone.
6. **Sealing.** Lock and hash everything, run the test once, then open the answer key.

## Design choices and why

Each row is one decision. The full reasoning, with pros, cons, alternatives and limits, is in `docs/decisions.md`.

| # | Step | Chosen | Over | Main reason | Main cost |
|---|---|---|---|---|---|
| D1 | Scope | 5 companies, 8 quarters, 4 metrics, 34 questions (after D35) | Many companies | Every answer must be hand-verifiable | Low power |
| D2 | Source | SEC company-facts API, own code | Frames API, bulk files, EdgarTools, paid data | Primary source with an accession on every fact | No segment data |
| D3 | Reproducibility | Frozen snapshot with checksums | Live fetch | Same numbers on every run | One moment in time |
| D4 | Storage | DuckDB, raw and clean layers | SQLite, Parquet, Postgres | Embedded SQL, every cleaning step visible | SQL can read files (D18) |
| D5 | Loads | Skip known accession numbers | Full reload | Safe reruns | Amendments need rules |
| D6 | Quarters | Frame field, duration check, flagged derived Q4 | Durations only, no Q4 | SEC's own choice, checked | Derived Q4 can mix filings |
| D7 | Tags | Per-company map of standard tags | One global tag, custom tags | Tagging differs by company | Each mapping is a judgment |
| D8 | Checks | Fail loudly, cited allowlists | Warnings, fill-ins | No silent gaps | More early stops |
| D9 | Reconciliation | About 6 values checked by the owner in filings | None, or paid data | The only check against the outside world | Spot check only |
| D10 | Table | Company-level, cited, machine-readable | Pair matrix, free text, LLM extraction | Cannot contain answers | Still one person's reading |
| D11 | Traps | Confirm or drop each from filing text | Assume them | No answer key built on memory | Fewer may survive |
| D12 | "Comparable" | Applies to metric and period, and is material (direction or 10%) | Any difference, pure judgment | Repeatable; size recorded | 10% is a convention |
| D13 | Questions | 34, plain analyst wording, controls with table notes | Templates, LLM-written, public sets | Tests unprompted flagging | Small set |
| D14 | Answer key | Separate files from questions | One file | Leak-proof by structure | Ids kept in sync |
| D15 | Split | Seeded, stratified, about 8 dev and 26 test (held-out questions all in test) | Hand-picked | No cherry-picking | Small dev set |
| D16 | Agent loop | Messages API, own loop | Managed Agents, Tool Runner, Agent SDK | Byte-exact recording and caps | More code |
| D17 | Model | `claude-opus-5-5`, fixed effort, fallback off | Cheaper or several models | Result about a strong model; no model mixing | Cost; no repeatability |
| D18 | Tools | Sandboxed SQL on a separate file, fact lookup, table lookup | Plain read-only connection | DuckDB SQL can read the answer key | Fiscal trap made easier |
| D19 | Fairness | One prompt line apart, one reminder | No enforcement | H2 needs the table actually used | Small asymmetry |
| D20 | Output | JSON with facts, formulas, flag, categories | Free text | Deterministic scoring | Flag nudges agents |
| D21 | Recording | Cassettes, pre-call cost checks | Final answers only | Free rescoring, audit trail | Replays are not new samples |
| D22 | Grading | Code with a fixed category list | LLM judge, humans, keywords | Repeatable, no grader bias | Neighbouring categories |
| D23 | Metrics | One bucket per answer; failures count as wrong | Skipping failures | No hidden failures | Tolerances are conventions |
| D24 | H1 | Baseline RNWC at least 30% | "Any", 50% | Can fail; practical meaning | Judgment call |
| D25 | H2 | Lower RNWC, value accuracy and false alarms held | Original two conditions | Cannot win by flagging everything | Adds a condition |
| D26 | Samples | 3 per question, if the cost is approved | 1 or 5 | The model cannot be made repeatable | Triples cost |
| D27 | References | Table rule, always flag, never flag | None | Shows what the LLM adds | May make the LLM look small |
| D28 | Intervals | Counts, cluster bootstrap, Wilson check | p-values | Honest at small n | Two interval types |
| D29 | Sealing | Cleanroom v0.2 lock, vault, guard | New code | Tested, enforced in code | Cross-repo dependency |
| D30 | Tooling | 3.12, uv, ruff, pytest, network-free CI | Version matrix, live CI | Fast, free, no keys | One Python version |
| D31 | Citations | Verify on day 1 | Day 7 | Check the premise first | Longer day 1 |
| D32 | Docs | Every decision with pros, cons, alternatives | End-of-project write-up | Reasons written when made | Slower commits |
| D33 | H2 claim | "A cited knowledge layer helps"; fixed reporting order with footnote against the table rule | "The agent reasons better" | Matches what the design can support | Narrower claim |
| D34 | Label evidence | Table frozen first; labels from filings and the rule, with quote and size | Table and questions written together | Anyone can check a label without the table | Slower labelling |
| D35 | Hold-out | One seeded trap category kept out of the table; 4 extra test questions; H3 | No hold-out | Separates copying from learning to look | H3 rests on 4 questions |
| D36 | Second labeler | Blind second labeler; agreement and kappa; scored with disputed questions dropped | None | Catches a shared misreading | See D38 |
| D37 | Sensitivity | Rescore at 5% and 20% materiality | One threshold | Shows if the result hangs on 10% | More tables |
| D38 | Labeler type | Open-weight model from a different family, run locally and pinned, plus a script that re-derives labels | A human, a closed model, a second Claude | Free, available, rerunnable by anyone | Not an accounting expert |
| D39 | Sealed files | Test questions and answers gitignored until the run; hashes committed | Commit everything | Nothing about the test set is public early | Files live on one machine |
| D40 | Local notes | Personal notes kept out of the repo | Keep in repo | Owner instruction | Two places to keep in step |
| D41 | Fragility | Smallest number of wrong labels that would overturn each conclusion | Random-noise simulation, nothing | One number for how much label quality matters | A worst-case floor, not an estimate |
| D42 | Label tiers | A factual, B clear, C borderline, set by rule before sealing; A and B as a second view | Confidence by feel, no tiers | Shows if a result rests on borderline labels | Cut-offs are conventions |
| D43 | Expert review | Last option, only on set triggers and only for the questions concerned | Expert labels everything | No dependence on access to an expert | May never happen |
| D44 | Ingestion | Polite `httpx` client, frozen snapshot that cannot be overwritten, exact decimal text, accession-keyed loads | Floats, row-by-row inserts | Exact raw layer, safe reruns | Synthetic test fixtures |

## Threat to validity: circularity

The same person writes the comparability table and the answer key, so the agent that reads the table could agree with the key for the wrong reason. The concern has several parts, each with its own safeguard:

| Concern | Safeguard | Decision |
|---|---|---|
| The agent copies the table | H2 is framed as "a cited knowledge layer helps", and a ten-line rule on the same table is scored next to the agent, which shows what the LLM adds beyond lookup | D33, D27 |
| The table was shaped to fit the questions | The table is frozen and hashed before any question exists. Every label cites the filing and a computed size, never the table | D34 |
| The test only covers traps the table lists | One trap category, drawn at random, is left out of the table; held-out questions show whether the agent copies or has learned to look | D35 |
| The labels reflect a misreading of a filing | An open-weight model labels every question blind and a script re-derives every label; disagreements are settled with a filing quote; results are rerun without disputed questions | D36, D38 |
| A few label errors decide the result | Each conclusion reports how many wrong labels would overturn it, and is shown again on clear-cut (tier A and B) questions only | D41, D42 |
| No expert has checked the labels | An outside expert (for example a professor) is the **last option**: asked only if the automated checks and a filing quote cannot settle a label, or if the result turns out to hang on 2 or fewer borderline labels, and then only for those questions | D43 |
| "Material" was drawn to suit the result | Results are rerun at 5% and 20% | D37 |

These safeguards do not make the labels objectively true. They make them cited, reproducible, independently checked and stress-tested, and they show how much any remaining label error could matter.

## Risk and limitations register

Each risk has an ID used in `docs/decisions.md`. "Remaining" is what stays true after the mitigation.

| ID | Risk or limit | Effect | Mitigation | Remaining |
|---|---|---|---|---|
| L1 | The same person writes the comparability table and the answer key | H2 may partly measure whether the agent can copy the table | Company-level table; table frozen first; labels from filings only (D34); held-out category (D35); blind open-weight labeler and mechanical re-derivation (D36, D38); table-rule contestant (D27); fixed reporting order (D33) | Measured, not removed. No human expert checks the labels |
| L2 | "Comparable" is a judgment, with a 10% materiality threshold | Another analyst could label some questions differently | Written rule (D12); trap size recorded so others can re-cut at 5% or 20% | The threshold is a convention |
| L3 | Low power: about 15 in-table traps, 4 held-out traps and 7 controls in the test set | Wide intervals; small differences mean nothing | Counts always shown; no significance claims; pre-set margins (D24, D25) | Results are descriptive |
| L4 | The `comparable` field prompts both agents to think about comparability | Measured RNWC is likely below the real unprompted rate | Stated on the first screen; equal for both agents | Lower bound only |
| L5 | The model may already know these companies' accounting from training | Scores partly reflect memorized knowledge | Both agents share it; H1 asks whether the agent flags unprompted, which memory does not guarantee | Cannot separate memory from reasoning |
| L6 | One model, one prompt, one effort setting | Results may not hold for other models or prompts | Everything pinned and hashed | No generality claim |
| L7 | The model cannot be made repeatable (no temperature control) | A rerun can give different answers | 3 samples per question (D26); cassettes keep the actual outputs | Sampling noise remains |
| L8 | XBRL gaps: missing discrete Q4, inconsistent tags, absent metrics, no segment data | Some metric-company-quarter cells are derived or missing; agents cannot see segment splits from the data | Flagged derived values; per-company tag map; cited allowlists; reconciliation | Data layer is narrower than the filings |
| L9 | Values are as last reported in the snapshot, not as first reported | A restated quarter shows the restated value | Accession recorded on every value; any filing that reported a value counts as a citation | Not a point-in-time dataset |
| L10 | One frozen snapshot | Results are about those 8 quarters | Freeze date and checksums recorded | Not a trend over time |
| L11 | Five fintechs only | Not representative of all cross-company comparisons | Stated scope | No claim beyond these firms |
| L12 | Fixed trap list (at most five categories) | Other real traps (non-GAAP, segments, M&A, currency) are untested | Stated scope | Real error rates may be higher |
| L13 | Exact category matching | A sound caveat under a neighbouring category scores as wrong | Category definitions in both prompts; also-accepted categories set at Checkpoint 1b | Some misclassification |
| L14 | footnote can get one reminder message the baseline never gets | Slight asymmetry | Recorded; compliance rate reported | Small |
| L15 | The table could carry hints toward answers | H2 inflated | Company-level only; no pair or question text; frozen and reviewed at Checkpoint 1a | Depends on review quality |
| L16 | Prompts tuned on dev questions | Overfit to the dev set | Small dev set; every prompt change logged; prompts locked before the test | Some tuning effect possible |
| L17 | Cost may exceed the cap | Forced to 1 sample | Dev cost measured first; owner approves the sealed run | Less stability information |
| L18 | DuckDB SQL can read files, including the answer key | A leak would void the result | Separate agent database, external access off, escape tests (D18) | Depends on the DuckDB settings working as documented, which tests check |
| L19 | Refusals and API errors mid-run | Lost answers | Counted as wrong; no fallback model; no reruns | A few answers may be lost |
| L20 | Model behaviour can change under the same ID over time | Hard to reproduce later | Dates and request IDs recorded; cassettes kept | Live reruns may differ |
| L21 | No independent accounting expert reviews the table or key by default | Errors of interpretation can go unnoticed | Citations on every field; quotes kept; fragility counts and tiers show how much errors could matter (D41, D42); expert review as the last option on set triggers (D43) | Expert review may never happen |
| L22 | Some cited sources were confirmed only through secondary coverage (Macabacus, DISE, SEC staff), and one claim was contradicted (Vals AI) | A figure could be quoted slightly wrong | Verification log with statuses (`docs/sources.md`); contradicted claims dropped; primary documents read before quoting their numbers | Secondary-only items flagged |
| L23 | The held-out test rests on 4 questions, and the held-out category's name is still in the list both agents see | H3 is a hint, not evidence; the name is a mild nudge | Reported as counts only; the nudge is the same for both agents; only categories invisible in the data are eligible | Weak signal |
| L24 | The second labeler is an open-weight LLM, not an accounting expert; it can misread filings, may share web training data with other LLMs, and the owner still settles disagreements | Label errors can survive; agreement is weaker evidence than agreement with a human expert | Blind input of whole filing notes; pinned weights and greedy decoding so anyone can rerun it; a script re-derives every label; each disagreement settled with a quote and its cause recorded; a rule-ambiguity gate (D38) | Not expert review. A human labeler is added if one becomes available |
| L25 | Rescoring at 5% and 20% changes which questions count as controls | Hard to compare reruns directly | Each rerun reports its own counts; reruns are descriptive only | Sensitivity, not proof |
| L26 | Sealed test files exist only on the owner's machine until the run | Loss before the run; no outside review of the test set in advance | Backups outside the repo; committed hashes prove a restored file is unchanged (D39) | Reviewers see the test set only afterwards |
| L27 | Fragility counts assume the worst case, and tier cut-offs are conventions | A count can understate robustness; the tier A and B view may be small | Both pre-set before sealing; reported next to, not instead of, the headline | Descriptive aids only |
| L28 | Test fixtures are synthetic copies of the company-facts format | Tests could pass while real files differ | Fixture structure copied from the SEC format; a trimmed real fixture added after the snapshot; the real load is checked by data checks on day 2 | Small until then |

## Related work

Verified on 2026-11-28; details and quotes in `docs/sources.md`.

- **NumTrace** (Zhu, White, Liu and Liu, arXiv 2610.34887, October 2026): number provenance within a single filing. The closest prior work.
- **Fin-RATE** (Jiang et al., arXiv 2602.07294, KDD 2026): cross-entity questions on SEC filings, scored for correctness by LLM judges against reference answers. It limits cross-entity questions to the same GICS sector and fiscal year, but does not score whether a comparison was valid.
- **FinVerBench** (Panda, arXiv 2605.29586, May 2026): summarizes FAITH as showing that "top models collapse from 95.6% accuracy on simple lookups to near 0% on multivariate calculations". FAITH itself was not read.
- **De Franco, Kothari and Verdi (2011)**, "The Benefits of Financial Statement Comparability", *Journal of Accounting Research* 49(4): 895 to 931. The accounting basis for why comparability matters.
- **Future work only:** FASB ASU 2024-03 (DISE) requires public companies to disaggregate certain income statement expenses for annual periods beginning after 15 December 2026, and interim periods beginning after 15 December 2027 (dates from secondary sources; the FASB text was not read). It targets comparability at the source and could be retested once those disclosures appear.

## Repo map

| File | What it is |
|---|---|
| `START_HERE.md` | Setup and the commands to run, in order |
| `CHANGELOG.md` | What was done, by date |
| `PLAN.md` | What gets built, the day plan with status, checkpoints |
| `docs/sources.md` | Every cited claim with its verification status and quote |
| `docs/decisions.md` | Every decision with pros, cons, alternatives and limits |
| `CLAUDE.md` | Working rules for Claude Code in this repo |
| `PROMPT.md` | The kickoff prompt, how it was interpreted, and reusable prompts |
| `docs/findings.md` | The sealed result only (not written yet) |

Sibling projects using the same sealed-evaluation toolkit: [Tells](https://github.com/BK5102/tells), [Reserve](https://github.com/BK5102/reserve), [Culprit](https://github.com/BK5102/culprit).
