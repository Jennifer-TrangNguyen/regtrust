# Layer 1 design: change mode

Status: **Proposed, Phase 1 (design before code).** Waiting for review and sign-off by the
system owner. Nothing in this document is implemented yet.

Every design decision below links to an entry in the
[governance log](../governance/governance-log.md) (for example `G-006`), and each entry cites the
paragraph of the MAS Guidelines on AI Risk Management it satisfies. Paragraph references use the
pipeline's IDs, pinned to a version: `mas-airm:5.25(c)` means paragraph 5.25(c) of
`mas-airm@2026-10-07`.

## 1. What change mode is

Layer 1 has two entry points that share one agent, one set of tools, one finding format and one
step log:

| | Full-review mode | Change mode |
| --- | --- | --- |
| Question it answers | "Does policy X cover regulation Y?" | "Regulation Y has a new version. Which of our policy clauses are now out of date, and which matter most?" |
| Started by | An analyst | A scheduled run that finds a new regulation version, or an analyst |
| Scope | Every paragraph of the chosen regulations | Only paragraphs that changed between two versions |
| Extra steps | None | Triage the changes, map their impact, rank the results |
| Output | Findings: covered / partly covered / missing | The same findings, each linked to the change that caused it, plus a priority |

Trang decided on 2026-12-08 to build change mode as a second entry point into Layer 1, not as a
separate component (`G-001`). The full-review mode is designed first; change mode reuses it and
adds three steps at the front (detect, triage, impact map) and one at the back (rank).

**Out of scope for now:** "practices" that are not written down. Change mode can only check
written policy text. Monitoring what staff actually do is a different problem.

## 2. The workflow, step by step

Who does each step is a design decision, not a default. The rule used here: a step is done by
plain code wherever plain code is good enough, because plain code is not AI under
`mas-airm:1.3` and footnote 6, is fully predictable, and needs no model risk controls (`G-005`).
The AI agent only does steps that need reading comprehension. A human decides anything that
changes what the bank believes about its compliance.

| # | Step | Done by | Input | Output | Log |
| --- | --- | --- | --- | --- | --- |
| 0 | **Detect** a new regulation version (designed in [regulation watch](regulation-watch.md), steps W0 to W6) | Code (watcher) + human | Watchlist of regulator pages and feeds | Change event: "new PDF link on the MAS Notice 626 page" | `G-007`, `G-038` |
| 1 | **Register** the version: URL, status, issue date, effective date(s) | Human | The regulator's publication | New `[[document.version]]` entry, confirmed by a named person | `G-007` |
| 2 | **Ingest and diff** | Code (existing pipeline) | The new PDF | Paragraphs, quality checks, `ParagraphChange` list | `G-007` |
| 3a | **Triage, mechanical**: identical text under a new number is "renumbering only" | Code | Diff with `similarity == 1.0` | Change items labelled `renumbered`; citations re-pinned | `G-005` |
| 3b | **Triage, judgement**: each added, removed or modified paragraph is "substantive", "wording only" or "unclear" | Agent proposes, human confirms | Old text, new text, word diff | Change items with a proposed label and a one-line reason that quotes the changed words | `G-009` |
| 4 | **Impact map**: find the policy clauses each substantive change touches | Agent + code | Substantive change items, policy sections, earlier approved findings | Impact links: (change, policy clause, how it was found) | `G-010` |
| 5 | **Re-check** each linked clause against the new paragraph | Agent (same logic as full review) | Policy clause, new paragraph text | Draft findings: covered / partly covered / missing | `G-013` |
| 6 | **Rank**: fill the severity rubric, compute urgency and priority | Agent fills severity with a quote; code computes the rest | Draft findings, effective dates, rubric | Priority per finding | `G-011` |
| 7 | **Review**: approve, edit or reject every finding and every triage label | Human | The review queue, ordered by priority | Approved findings | `G-012`, `G-013` |
| 8 | **Report**: a change-impact report built only from approved findings | Code | Approved findings | Report for the policy owner | `G-013` |

Two steps deserve a closer look, because that is where change mode can fail silently:

- **Step 3b is the riskiest step in the whole mode.** If the agent labels a real new obligation
  as "wording only", nothing downstream ever sees it: no impact map, no finding, nothing for a
  human to reject. So "wording only" is never a final answer from the agent. Every triage label
  goes to a human, shown with the word diff, before the change is dropped (`G-009`). This is the
  place where automation bias would do the most harm (`mas-airm:5.9`).
- **Step 4 can only find what it looks for.** If it relied only on links from earlier approved
  findings, any mapping that full review missed would be missed again here. So it uses three
  routes and records which route found each clause (`G-010`):
  1. *Prior links:* approved findings that cite the old paragraph.
  2. *Explicit references:* policy clauses that quote the paragraph number (plain code search).
  3. *Semantic search:* the agent searches the policy text for the obligation. This is the only
     route that can find clauses for a newly **added** paragraph, which has no prior links.

## 3. "Updates itself": what may change without a human

Trang's goal is an agent that "updates itself" when a new regulation arrives. Under
`mas-airm:5.25(c)`, AI that updates automatically needs a strict justification and a clear list of
what may be updated automatically. The answer here: **only its regulation data, and only after a
human registers the new version** (`G-006`, `G-007`).

| Change | Automatic? | Control |
| --- | --- | --- |
| A watched page or feed changes, and a change event is raised | Yes | A person triages every event; noise is counted, not deleted (`G-038`) |
| New regulation text enters the store | Yes, after step 1 | Blocking quality checks in the pipeline; `sha256` of the source file kept |
| A new version becomes "in force" for full-review mode | **No** | Human confirms status and effective date(s), recorded with name and date |
| Policy clauses re-checked against a changed paragraph | Yes, as drafts | Drafts are invisible outside the review queue until approved |
| Prompts, tools, tool permissions, rubric, thresholds | **No** | Change request, benchmark re-run, sign-off, version bump (`mas-airm:5.25(a)`, `5.25(b)`) |
| LLM model or model version | **No** | Treated as a significant change: full benchmark re-run before use (`G-020`) |

Why the in-force switch needs a human, even though it is "just data": the version marked in
force decides which text **every** future full review cites. Flipping it changes the behaviour
of the whole system, which footnote 49 of the guidelines lists as a change to consider
("possible impact of the change on downstream AI systems").

## 4. Data

Change mode reuses the full-review data model and adds the records below. Field names are a
proposal; they must match whatever the full-review design settles on.

### 4.1 Regulation version (extends `sources.toml` and the `versions` table)

| Field | Why |
| --- | --- |
| `issued` | Date the regulator published it. Today's `label` is this date. |
| `effective` | Date it takes effect. Drives urgency. Entered by a human from the document. |
| `effective_by_section` | Optional overrides. Needed in practice: `mas-airm:1.8` itself gives Sections 3–4 one date (7 Oct 2027) and Sections 5–6 another (7 Oct 2028). |
| `status` | Add `issued-not-yet-effective` to `in-force`, `superseded`, `consultation`. This window is exactly what change mode is for. |
| `registered_by`, `registered_on` | Data approval record (`mas-airm:5.4(g)`). |

**Data issue found while writing this:** `sources.toml` lists `mas-airm` 2026-10-07 as
`in-force`, but `mas-airm:1.8` says the guidelines take effect on 7 October 2027. The pipeline
has no way to say "issued but not yet effective". This should be fixed in the first code PR
(`G-023`).

### 4.2 Version-pinned citation

Today `para_id` is `doc_id:number`, the same across versions. That is right for following a
paragraph through time, but not enough for a citation: after a renumbering, `mas-n626:6.14` in
the new version may be a different paragraph from `mas-n626:6.14` in the old one. Every
citation stored in a finding therefore carries:

```
{ "para_id": "mas-n626:6.14A", "version": "2025-06-30", "text_hash": "3f9c…" }
```

The `text_hash` lets code (and later Layer 2) check that the cited text is the text the agent
actually read (`G-008`).

### 4.3 Change item

One per changed paragraph in a version pair.

| Field | Example / note |
| --- | --- |
| `change_id` | `chg:mas-n626:2022-03-01..2025-06-30:6.14A` (stable, derived from the diff) |
| `kind` | `added` / `removed` / `modified` / `renumbered` (from the pipeline) |
| `old_cite`, `new_cite` | Version-pinned citations (either may be empty) |
| `triage_label` | `renumbering` / `wording-only` / `substantive` / `unclear` |
| `triage_by` | `code` or `agent` |
| `triage_reason` | One line that quotes the changed words |
| `triage_confirmed_by`, `triage_confirmed_on` | The human who confirmed or overrode the label |

### 4.4 Impact link

| Field | Note |
| --- | --- |
| `change_id` | Which change |
| `policy_clause` | Version-pinned policy citation, e.g. `pol-aml:4.2@v3` |
| `route` | `prior-link` / `explicit-reference` / `semantic-search` / `human-added` |
| `finding_id` | The draft finding the re-check produced |

`human-added` links (clauses the reviewer added because the agent missed them) are the most
useful monitoring signal in this mode (section 7).

### 4.5 Finding (extends the full-review finding)

| Field | Note |
| --- | --- |
| `mode` | `full-review` or `change` |
| `change_id` | Empty in full-review mode |
| `severity` | Rubric level S1–S4, plus `severity_quote`: the words in the new paragraph that justify it |
| `urgency` | U1–U4, computed by code from the effective date |
| `tier` | 1 to 3, computed by code from severity and gap status (section 5) |
| `review` | `pending` / `approved` / `edited` / `rejected`, with reviewer and date |

### 4.6 Step log

Shared with full-review mode. Each entry: `run_id`, `mode`, `trigger` (`schedule` or the
person's name), `step`, `tool`, inputs and outputs by ID, `model` and `model_version`,
`prompt_version`, `rubric_version`, timestamp, and the agent's stated reason for the step
(`G-014`). Findings and change items point back to the step that created them.

## 5. Ranking rubric

The agent does not rank. It picks a severity level from a written rubric and must quote the words
that justify it. Code checks the quote exists in the cited paragraph, then computes the rest
(`G-011`). The levels and weights below are a **first proposal**; `mas-airm:5.14(a)` expects
thresholds to be agreed by the business owner, developer and reviewer before use.

**Severity (agent, with quote)**

| Level | Meaning | Typical wording |
| --- | --- | --- |
| S4 | New prohibition, or a new mandatory control whose absence is a breach | "shall not", "must", "is prohibited" |
| S3 | An existing obligation tightened: wider scope, lower threshold, shorter deadline | changed numbers, added "including" lists |
| S2 | New documentation, record-keeping or reporting duty | "maintain records", "document", "report to" |
| S1 | Clarification, example or guidance wording | "for example", "may", "should consider" |
| S0 | Relaxation: a duty removed or narrowed, a new permission or concession, or a whole paragraph deleted | "upon request" replacing a set duty, "may ... in lieu of", "Deleted" |

S0 was added on 2026-12-08 (decided by Trang, `G-032`). A relaxation is still a **substantive**
change at triage, never wording only: the policy may now be stricter than needed, or cite a rule
that no longer exists, and the policy owner should decide. Check before using S0 that the duty
has not simply moved to another paragraph (MAS 626 6.7 in 2025 says "Deleted", but its duty moved
into 6.6).

**Urgency (code, from the effective date and today's date)**

| Level | Days to effective date |
| --- | --- |
| U4 | Already effective, 90 days or fewer, **or unknown** |
| U3 | 91 to 180 |
| U2 | 181 to 365 |
| U1 | More than 365 |

A missing effective date counts as most urgent, never least. The safe failure is "too early",
not "too late".

**Gap status (agent, as in full review):** missing, partly covered or covered.

**Priority: tiers by severity, then deadline** (decided by Trang on 2026-12-08, `G-011`).

| Tier | Which findings | Within the tier |
| --- | --- | --- |
| 1 | S4 or S3 change, and the policy is **missing** or **partly covered** | Nearest effective date first (U4 before U1); then missing before partly covered |
| 2 | Every other gap (S0 to S2, missing or partly covered) | Nearest effective date first; then higher severity, so S0 comes last |
| 3 | Clause still **covered** after the change, including most relaxations | Nearest effective date first. These only need a quick confirmation |

A relaxation (S0) cannot create a gap. When its re-check still finds one, the gap was already
there; it goes to Tier 2, after every S1 and S2 item, because it is real but not caused by this
change.

Why tiers rather than multiplying the scores: a multiplied score ranks a new prohibition due in
two years (S4 × U1) level with a clarification due next week (S1 × U4). A serious change needs
months of remediation (new controls, systems, training), so it has to start early whatever its
deadline. Tiers also give each position a reason a reviewer can read in one line: "Tier 1
because it is a new prohibition and our policy does not cover it" (`mas-airm:5.6`).

Each item in the queue shows its tier, its three scores and the severity quote. The tier rules
are plain code, not a model judgement.

**Industry basis.** Ranking compliance work by risk is standard practice:

- **ISO 37301:2021** (compliance management systems), clause 4.5 asks for processes to "identify
  new and changed compliance obligations" and "evaluate the impact of the identified changes".
  Clause 4.6 asks the organisation to "identify, analyse and evaluate its compliance risks", and
  to reassess them "whenever there are material changes". Change mode does exactly this, and
  the tiers are the "evaluate" step.
- **BCBS, *Compliance and the compliance function in banks* (April 2005).** Paragraph 8: a bank
  should "set priorities for the management of its compliance risk in a way that is consistent
  with its own risk management strategy". Under Principle 7, paragraph 35 asks the compliance
  function to keep senior management "informed on developments" in compliance laws and rules;
  paragraph 37 to "on a pro-active basis, identify, document and assess the compliance risks";
  paragraph 39 to "promptly follow up any identified deficiencies, and, where necessary,
  formulate proposals for amendments"; and paragraph 43 says the compliance programme "should
  be risk-based". The paper does not prescribe a ranking method. The tiers are our way of
  making these priorities explicit.
- **MAS FEAT principles (2018, updated 2019).** Principle 4 asks that AI-driven decisions be
  "regularly reviewed so that models behave as designed and intended", and Principle 7 asks
  that use of AI be "approved by an appropriate internal authority". The tiers make the order
  reviewable and the human approval meaningful. FEAT's Transparency principles (12 to 14) are
  about explaining decisions to customers ("data subjects"), so they apply here only by
  analogy. The explainability duty that applies directly is `mas-airm:5.5` and `5.6`.

## 6. Guardrails specific to change mode

All Layer 1 guardrails apply (read-only tools, fictional policies only, a human approves every
finding). Change mode adds:

1. **Scheduled runs produce drafts only.** Nothing a scheduled run produces is shown outside
   the review queue until a person approves it (`G-013`).
2. **The queue is ordered, never filtered.** Low-priority items are not hidden, and a run is
   only "reviewed" when every item has a decision. Large changes are split into review batches
   so the reviewer does not rubber-stamp item 80 (`G-012`; `mas-airm:5.9` names decision
   fatigue).
3. **Regulation text is untrusted input.** A document fetched from the web, or imported by hand,
   could contain text that tries to instruct the agent. The agent treats paragraph text as data,
   tools are read-only, and the benchmark includes an injection case (`G-015`).
4. **Kill switch and manual fallback.** A config flag turns change mode off. The fallback needs
   no AI: the analyst reads `regtrust diff --verbose`, which already exists (`G-016`).

## 7. Testing before use, and monitoring after

**Before use** (`G-017`): a change-mode slice of GapBench.

- One real version pair: `mas-n626` 2022-03-01 → 2025-06-30.
- Synthetic amendments of the fictional bank's regulations, with a hand-made answer key: which
  changes are substantive, which policy clauses each one touches, and the expected status.
- Edge cases: renumbered *and* modified; a paragraph split in two; a removed paragraph that a
  policy still relies on; no effective date; staged effective dates (as in `mas-airm:1.8`); a
  paragraph containing injected instructions.

Measures and thresholds, agreed by Trang on 2026-12-08 (`G-017`):

| Measure | Threshold | Why this one |
| --- | --- | --- |
| Recall of substantive changes at triage | ≥ 0.95 | A missed substantive change is invisible later |
| Impact-map recall (clauses found / clauses in answer key) | ≥ 0.90 | Same reason |
| Status accuracy on re-checked clauses | Same threshold as full review | Shared logic |
| Severity agreement with hand labels | ≥ 0.80 exact, 1.00 within one level | Ranking only orders the queue, so near-misses are tolerable |
| Citations that resolve to the cited version and hash | 1.00 | Plain code check; any failure is a defect |
| **Hard rule:** substantive S4 changes (new prohibitions or mandatory controls) missed at triage | 0. Any miss fails the run, whatever the recall | The costliest error; a 95% average must not hide it |

The status-accuracy threshold is set in the full-review design and reused here.

**After use** (`G-018`), tracked per run with an early-warning and an action level:

- Share of triage labels the reviewer overturned, split by label. Overturned "wording only" is
  the critical one.
- Clauses the reviewer added by hand (`route = human-added`): misses by the impact map.
- Severity levels changed by the reviewer.
- Days between detection and the last review decision, against days to the effective date.
- Failed or partial runs.

## 8. Risk materiality and accountability

Change mode changes the risk profile of Layer 1, so it gets its own entry in the AI inventory
and its own risk materiality assessment, under the same AI system (`G-001`, `G-003`):

- **Reliance goes up** (`mas-airm:4.12(c)`): a scheduled run starts without a person, and the
  person only reviews what the agent surfaced. The hidden reliance is on steps 3b and 4.
- **Impact is a new kind** (`mas-airm:4.12(a)`): a missed or late change can mean an AML
  obligation goes unmet after it takes effect (`mas-airm:1.9(d)`).
- **It does not qualify for basic governance** under `mas-airm:2.3`, even though "initial
  review of documents for internal reference" appears in `mas-airm:2.4(c)`. Its output drives
  compliance remediation, so poor performance could have a material regulatory impact
  (`G-002`).

Proposed owner: **Trang**, as system owner and finding approver, until a bank deploys it
(`G-004`).

## 9. Challenges and open questions for Trang

These are places where the guidelines push back on the current plan.

1. **You are developer, owner and approver at once.** `mas-airm:5.18` expects pre-deployment
   review by people not involved in development, and `mas-airm:5.19` expects formal independent
   validation for high-materiality use cases. A one-person project cannot meet that literally.
   Proposal: record it as a known limitation, use Layer 2 (different model family) as partial
   independent challenge, and ask one outside person to peer-review the design under
   `mas-airm:5.20` before the first real run (`G-019`). **Decided 2026-12-08:** this approach,
   with the reviewer still to be named.
2. **Triage confirmation costs reviewer time.** Asking a human to confirm every triage label
   is the safe choice, but on a large amendment it is tedious. An alternative is to auto-accept
   "wording only" when the word diff changes only punctuation or capitalisation (plain code, not
   AI). I recommend starting with full confirmation and relaxing it only with benchmark
   evidence.
3. **Who registers new versions in a real bank?** Step 1 needs a named role. For now it is you.
4. ~~**Rubric weights.**~~ Decided 2026-12-08: tiers by severity, then deadline (section 5,
   `G-011`).
5. **FEAT mapping.** `mas-airm:1.2` says the FEAT principles continue to apply. The governance
   log maps decisions to `mas-airm` paragraphs only, because FEAT is not yet in the pipeline.
   Adding FEAT as a source would let the log cite it the same way.
