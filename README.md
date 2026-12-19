# RegTrust

**An AI agent audits financial institutions' policies against Singapore (MAS) regulations, with a second AI auditing the first one.**

> Work in progress. This project showcases how much intervention that human professionals should put in the loop, especially in the verifying phase!

Banks are starting to use AI for compliance work, but an AI that misses a gap, invents one, or
cites a rule that was replaced last year is worse than no AI at all. RegTrust builds both sides:

| Layer | What it does |
| --- | --- |
| **Layer 1: audit agent** | Reads a bank policy and the relevant regulations, and reports each requirement as covered, partly covered or missing, citing both the policy clause and the regulation paragraph. |
| **Layer 2: AI auditor** | Checks the agent's work: on a benchmark with planted gaps (offline), and on every run, finding by finding and citation by citation (live). |

## Scope

RegTrust is scoped to the **Singapore market only**:

- **Regulations audited:** MAS regulations, starting with MAS Notice 626 (AML/CFT for banks) and
  the MAS Guidelines on AI Risk Management, and MAS Notice 314 (AML/CFT for direct
  life insurers).
- **The system's own governance:** the MAS Guidelines on AI Risk Management and the MAS FEAT
  principles.

Earlier work also built a Hong Kong (HKMA) source and benchmark case. They stay in the repository
and its tests, but are outside the current scope and are not extended (G-056). Wider scope is
described under [Future directions](#future-directions).

Governance is built in from the start, not added at the end: every design decision is recorded
in the [governance log](docs/governance/governance-log.md) with the paragraph of the MAS
Guidelines on AI Risk Management it satisfies. Design documents are in
[`docs/design/`](docs/design/).

## Quick start

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run regtrust run          # download, parse, check, store and diff every source
uv run regtrust show mas-n626 2.1               # a paragraph from the version in force
uv run regtrust diff --doc mas-n626 --verbose   # what changed between versions
```

Some regulator websites block automated downloads. If `regtrust run` reports that a source
"did not return a PDF", open the link from [`sources.toml`](sources.toml) in your browser, save
the PDF, and add it by hand:

```bash
uv run regtrust import mas-n626 2025-06-30 path/to/downloaded.pdf
uv run regtrust ingest
uv run regtrust diff --verbose
```

## Component 1: the regulation pipeline

`regtrust run` takes each regulation listed in [`sources.toml`](sources.toml) through five steps:

1. **Fetch** every published version (older versions are kept on purpose).
2. **Parse** the PDF into numbered paragraphs with stable IDs such as `mas-n626:6.14A`, keeping
   the section and sub-heading, amendment tags like `[MAS Notice 626 (Amendment) 2025]`, and HKMA
   margin references. Running headers, page numbers, contents pages, small-font footnotes and
   struck-through (deleted) text are removed.
3. **Check** data quality: no paragraphs found, duplicate numbers, numbering gaps, suspiciously
   short paragraphs, too much text outside numbered paragraphs, or a "new" version identical to
   the last. Errors stop a version from being stored; warnings are reported.
4. **Store** each version in a local DuckDB file. Re-running replaces, never duplicates.
5. **Diff** consecutive versions. Matching runs on identical text first, then paragraph number,
   then near-identical text, so inserting one paragraph is reported as one addition plus
   renumbering, not as every later paragraph "modified".

Why versions matter: MAS Notice 626 was revised on 30 June 2025, replacing the 1 March 2022
version. An assistant that quotes the 2022 text is wrong even though the quote is real. Layer 2
tests for exactly this.

### What the first run on real documents caught

The parser was first written against synthetic PDFs, then run on the real MAS and HKMA files.
That run exposed four problems, each now fixed and covered by a regression test in
[`tests/test_real_world_cases.py`](tests/test_real_world_cases.py):

| Problem on real data | Symptom | Fix |
| --- | --- | --- |
| Inserted paragraphs such as 6.14A, 6.17A | Merged into the previous paragraph; the diff showed no additions | Paragraph numbers may end in a letter, and sort as 6.14 < 6.14A < 6.15 |
| Marked-up versions show deleted text struck through | Old and new wording mixed together ("aA bank") | Characters crossed by a horizontal rule at mid-height are dropped; underlined insertions are kept |
| A wrapped line starting "Schedule 2; ..." | Read as a new schedule, mislabelling every later paragraph | Annex and schedule headings must stand on a line of their own |
| Diff output | "paragraph 6. 5" instead of "6.5" | The diff keeps each word's original spacing |

The numbering-gap check flagged the third problem automatically, which is what the quality
checks are for.

### Sources

| ID | Document | Versions |
| --- | --- | --- |
| `mas-n626` | MAS Notice 626, AML/CFT for banks | 2022-03-01 (superseded), 2025-06-30 (in force) |
| `mas-airm` | MAS Guidelines on AI Risk Management | 2026-10-07 (issued; takes effect 7 Oct 2027, Sections 5 and 6 by 7 Oct 2028) |
| `mas-n314` | MAS Notice 314, AML/CFT for direct life insurers | 2025-06-30 (in force from 1 July 2025) |
| `hkma-amlcft-ai` | HKMA AML/CFT Guideline for Authorized Institutions | May 2023 (in force from 1 June 2023) |

### Source documents

This repository contains links to official publications, not the publications themselves.
`regtrust fetch` (or `regtrust import`, for files you download yourself) puts them in
`data/raw/` on your machine, which is never committed. Please read each regulator's website
terms of use.

## Layer 1 agent

The agent's tools, step log, runner and core (prompts, tool loop, guardrails) are in
[`src/regtrust/agent/`](src/regtrust/agent/). The [agent core guide](docs/guides/agent-core-guide.md)
explains how they fit together.

```bash
uv sync --extra agent                                # the Gemini and Claude SDKs
cp .env.example .env                                 # then put your GEMINI_API_KEY in .env
uv run regtrust agent tools kb-ai-full               # the tools the model sees
uv run regtrust agent run kb-ai-full --core demo     # a no-AI stand-in; fails on purpose
uv run regtrust agent run kb-ai-full                 # the real core (provider set in agent.toml)
```

### Try it yourself, with your own API key

The agent calls an AI model, and each person who runs it uses **their own** API key. No key is
included in this repository, and none is shared.

1. **Get a key.** Either:
   - **Gemini (free tier, the default):** sign in to [Google AI Studio](https://aistudio.google.com)
     with a Google account and create a key ([Google's instructions](https://ai.google.dev/gemini-api/docs/api-key)).
     No payment card is needed for the free tier.
   - **Claude (paid):** create a key in the [Claude Console](https://platform.claude.com)
     ([Anthropic's instructions](https://platform.claude.com/docs/en/get-api-key)), then in
     `agent.toml` set `provider = "anthropic"` and `id = "claude-opus-5-5"`.
2. **Put it in `.env`.** From the project folder:
   ```bash
   cp .env.example .env
   ```
   Open `.env` and paste your key after `GEMINI_API_KEY=` (or `ANTHROPIC_API_KEY=`), with no
   quotes or spaces.
3. **Install, load the regulation text, run:**
   ```bash
   uv sync --extra agent
   uv run regtrust run                  # or `import` + `ingest`, see Quick start
   uv run regtrust agent run kb-ai-full
   ```
   The report at the end says PASS or FAIL against the GapBench pass marks.

Your key stays on your machine: `.env` is listed in `.gitignore`, so git never commits it, and
`.env.example` holds only the empty names. Never paste a key into a file other than `.env`, an
issue or a pull request. If a key leaks, delete it in AI Studio or the Console and make a new one.

The Gemini free tier has rate limits, so a run can take a while; the SDK waits and retries by
itself. Google may use free-tier prompts to improve its products, so only fictional and public
data may ever be sent through it (`G-058`). Everything in GapBench is fictional or public.

Each run writes `runs/<run>.json` (scored by GapBench) and a model transcript next to it.

## Review and reporting

Every finding leaves the agent as `pending`. A person approves, edits or rejects each one, and
only approved or edited findings reach a report (G-013, G-054, G-062).

```bash
uv run regtrust review queue runs/<run>.json                       # findings in review order
uv run regtrust review decide runs/<run>.json <finding_id> approved --by "Your Name"
uv run regtrust review decide runs/<run>.json <finding_id> rejected --by "Your Name" --note "why"
uv run regtrust report export runs/<run>.json -o approved.csv       # for Power BI or Excel
uv sync --extra dashboard
uv run regtrust report app --run runs/<run>.json                    # Board and analyst views
uv run regtrust report app --demo                                   # demo data, clearly marked
```

The Board view shows a headline sentence, open gaps by priority tier, and the agent's benchmark
scores against a no-AI baseline. The analyst view adds a heatmap of regulation parts by policy
area, a treemap of obligations, and the approved findings table. Every view carries a trust
strip: share human-reviewed, GapBench result, reviewer overturn rate, and which regulation text
was used. The change funnel, open-gap burn-down, remediation timeline and control 2x2 are planned;
they need change-mode runs over time, remediation dates and control assessment (plan D).

### Regulatory change track

Each paragraph the diff finds changed goes on a change list. A named person moves it through six
stages: spotted, triaged, impact assessed, plan approved, implemented, closed. How much checking
an item needs depends on its tier, and every move is kept (G-063).

```bash
uv run regtrust change scan --doc mas-n626          # add changed paragraphs to the change list
uv run regtrust change list --open                  # or --csv change-list.csv
uv run regtrust change triage <item> --applies yes --effective 2025-06-30 --by "Your Name"
uv run regtrust change assess <item> --severity S3 --status missing --clauses "6.2" --by "Your Name"
uv run regtrust change plan <item> --owner "Owner Name" --due 2026-03-31 --by "Your Name"
uv run regtrust change implement <item> --evidence "Policy v3.2, clause 6.2" --by "Owner Name"
uv run regtrust change close <item> --by "Second Person"   # Tier 1 needs someone else
uv run regtrust change digest --as-of 2026-12-19          # weekly digest, Markdown
```

## Roadmap

| # | Component | Status |
| --- | --- | --- |
| 1 | Regulation pipeline | Done |
| 2 | Layer 1: policy gap agent, with two ways in: full review, and change mode (re-check affected policies when a regulation changes, ranked by risk and urgency) | In progress: plumbing and agent core built and tested with a scripted model; first live GapBench run next ([guide](docs/guides/agent-core-guide.md)); change mode [designed](docs/design/layer1-change-mode.md) |
| 3 | GapBench: fictional bank policies with planted gaps, answer keys and the scoring harness | In progress ([design](docs/design/gapbench.md)): AI-policy and AML cases built, plus a real MAS 626 change-mode case (2024 → 2025) |
| 1b | Regulation watch: watchlist, change detection, acquisition with a manual fallback | Designed ([design](docs/design/regulation-watch.md)); a minimal MAS-only watch is next. Dagster and regulators outside Singapore are parked (G-055, G-056) |
| 3b | Insurance: MAS Notice 314, a fictional life insurer (Kestrel Bay Life), a GapBench case | Built: case `kb-aml-life-full`, 28 obligations; answer key reviewed by Trang, outside review pending (G-048) |
| 2b | Regulatory intelligence: a change list and a weekly digest that tracks each change from spotted to closed | Built, first version: change list, stage tracker and weekly digest (G-063). Agent-drafted summaries designed (G-053); the audit issue track is next |
| 2c | Control assessment: regulation → policy → control → evidence; test of design by the agent, test of operating effectiveness in plain code | Designed (G-049 to G-052) |
| 6b | Reporting: Board view and analyst view built from approved findings only, with a trust strip | Built, first version: review log, Board and analyst dashboard, CSV export (G-054, G-062) |
| 4 | Layer 2: offline auditor (benchmark scoring, judge calibration) | Planned |
| 5 | Layer 2: live auditor (per-run checks, audit reports, human review queue) | Planned |
| 6 | Scorecard and regression monitoring | Planned |
| 7 | Governance pack: model cards, risk assessment, MAS FEAT mapping | Planned |

Design documents live in [`docs/design/`](docs/design/), starting with
[Layer 1 change mode](docs/design/layer1-change-mode.md). Every design decision is recorded in
the [governance log](docs/governance/governance-log.md) with the paragraph of the MAS Guidelines
on AI Risk Management it satisfies.

## Future directions

None of this is built. These are directions after the Singapore scope is complete.

1. **More risk categories.** Extend beyond AML/CFT and AI risk to other areas a compliance team
   covers, such as technology risk, outsourcing, conduct and data protection, each with its own
   fictional policies and GapBench cases.
2. **Monitoring across those categories.** Add each category's regulations to the watchlist, so
   change detection, change mode and the weekly digest cover every category the institution
   tracks.
3. **Other markets the institution operates in.** Add each market's regulations and
   AI-governance expectations to the **same core**, not as a separate pipeline per market:
   - **Per-regulator ingestion adapters.** Each regulator gets one adapter behind a common
     interface (fetching, parsing into numbered paragraphs, feed handling); storage, quality
     checks, diffing, the agent and GapBench stay shared
     ([design](docs/design/regulation-watch.md#5-regulator-adapters)).
   - **Jurisdiction as data.** A bank profile lists the markets, licences and topics of each
     entity; every source and finding carries its jurisdiction, and a run only uses the sources
     that apply to the entity under review.
   - **A common control framework.** One set of control objectives, with each requirement mapped
     both to its MAS source and to the matching local source, so a control is designed once and
     tested against every market it serves. The system's own AI governance maps the same way:
     MAS AIRM and FEAT as the baseline, plus each market's AI expectations.

   Adding a market is a change of scope of use, so each one needs an inventory update and its
   own GapBench case before use (G-043, G-056).

## Why an AI auditor can be trusted

1. Plain code checks first: does each cited paragraph exist, and does the quote match it?
2. The judge comes from a different model family than the agent it checks.
3. The judge's verdicts are compared with hand labels, and the agreement rate is published.
4. A person makes the final call on anything flagged.

## Licence

MIT
