# RegTrust

**An AI agent audits bank policies against MAS and HKMA rules. A second AI audits the agent.**

> Work in progress. The regulation pipeline (component 1) is done. The audit agent, the benchmark
> and the auditor follow; see the roadmap below.

Banks are starting to use AI for compliance work, but an AI that misses a gap, invents one, or
cites a rule that was replaced last year is worse than no AI at all. RegTrust builds both sides:

| Layer | What it does |
| --- | --- |
| **Layer 1: audit agent** | Reads a bank policy and the relevant regulations, and reports each requirement as covered, partly covered or missing, citing both the policy clause and the regulation paragraph. |
| **Layer 2: AI auditor** | Checks the agent's work: on a benchmark with planted gaps (offline), and on every run, finding by finding and citation by citation (live). |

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
| `hkma-amlcft-ai` | HKMA AML/CFT Guideline for Authorized Institutions | May 2023 (in force from 1 June 2023) |

### Source documents

This repository contains links to official publications, not the publications themselves.
`regtrust fetch` (or `regtrust import`, for files you download yourself) puts them in
`data/raw/` on your machine, which is never committed. Please read each regulator's website
terms of use.

## Layer 1 agent

The agent's tools, step log and runner are in [`src/regtrust/agent/`](src/regtrust/agent/). The
agent core (prompts, tool loop, guardrails) is written separately; start with the
[agent core guide](docs/guides/agent-core-guide.md).

```bash
uv sync --extra agent                                # the Claude API SDK
uv run regtrust agent tools kb-ai-full               # the tools the model sees
uv run regtrust agent run kb-ai-full --core demo     # a no-AI stand-in; fails on purpose
uv run regtrust agent run kb-ai-full                 # the real core (needs Claude API credentials)
```

Each run writes `runs/<run>.json` (scored by GapBench) and a model transcript next to it.

## Roadmap

| # | Component | Status |
| --- | --- | --- |
| 1 | Regulation pipeline | Done |
<<<<<<< HEAD
<<<<<<< HEAD
| 2 | Layer 1: policy gap agent, with two ways in: full review, and change mode (re-check affected policies when a regulation changes, ranked by risk and urgency) | In progress: plumbing built (tools, step log, runner); agent core being written ([guide](docs/guides/agent-core-guide.md)); change mode [designed](docs/design/layer1-change-mode.md) |
| 3 | GapBench: fictional bank policies with planted gaps, answer keys and the scoring harness | In progress ([design](docs/design/gapbench.md)): AI-policy and AML cases built; real MAS 626 change-mode pair still to add |
=======
| 2 | Layer 1: policy gap agent, with two ways in: full review, and change mode (re-check affected policies when a regulation changes, ranked by risk and urgency) | Next (change mode [designed](docs/design/layer1-change-mode.md)) |
| 3 | GapBench: fictional bank policies with planted gaps, answer keys and the scoring harness | In progress ([design](docs/design/gapbench.md)): AI-policy and AML cases built, plus a real MAS 626 change-mode case (2024 → 2025) |
>>>>>>> origin/main
=======
| 2 | Layer 1: policy gap agent, with two ways in: full review, and change mode (re-check affected policies when a regulation changes, ranked by risk and urgency) | Next (change mode [designed](docs/design/layer1-change-mode.md)) |
| 3 | GapBench: fictional bank policies with planted gaps, answer keys and the scoring harness | In progress ([design](docs/design/gapbench.md)): AI-policy and AML cases built, plus a real MAS 626 change-mode case (2024 → 2025) |
>>>>>>> 101e9cd76080a755afb10e3469b3b1c03242ba21
| 4 | Layer 2: offline auditor (benchmark scoring, judge calibration) | Planned |
| 5 | Layer 2: live auditor (per-run checks, audit reports, human review queue) | Planned |
| 6 | Scorecard and regression monitoring | Planned |
| 7 | Governance pack: model cards, risk assessment, MAS FEAT mapping | Planned |

Design documents live in [`docs/design/`](docs/design/), starting with
[Layer 1 change mode](docs/design/layer1-change-mode.md). Every design decision is recorded in
the [governance log](docs/governance/governance-log.md) with the paragraph of the MAS Guidelines
on AI Risk Management it satisfies.

## Why an AI auditor can be trusted

1. Plain code checks first: does each cited paragraph exist, and does the quote match it?
2. The judge comes from a different model family than the agent it checks.
3. The judge's verdicts are compared with hand labels, and the agreement rate is published.
4. A person makes the final call on anything flagged.

## Licence

MIT
