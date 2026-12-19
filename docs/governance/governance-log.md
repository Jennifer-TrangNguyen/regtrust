# Governance log

A living record of each design decision in RegTrust and the paragraph of the
**MAS Guidelines on Artificial Intelligence Risk Management** it satisfies.

## How to use this log

- **Source.** Paragraph references are to `mas-airm@2026-10-07`, the version stored by the
  regulation pipeline, written as the pipeline's paragraph IDs: `mas-airm:5.25(c)` is paragraph
  5.25, item (c). Each citation was checked against the text of the PDF, not written from
  memory.
- **One entry per decision.** Entries are never deleted. A decision that is replaced gets status
  `superseded` and a pointer to the entry that replaces it.
- **Status.** `proposed` until the system owner signs it off; then `approved`, with name and
  date. Merging the pull request that adds an entry counts as sign-off, and the approver and
  date are filled in at merge.
- **Self-check.** `mas-airm` is itself a watched source. When MAS issues a new version, change
  mode runs against this log the same way it runs against a bank policy (`G-021`), so entries
  that cite a changed paragraph are flagged for review.

## Index

| ID | Decision | Main paragraphs | Status |
| --- | --- | --- | --- |
| G-000 | Apply the guidelines in full from day one, ahead of their effective dates | 1.8, 1.5, 1.3 | proposed |
| G-001 | Change mode is a second entry point into Layer 1, inventoried as its own use case | 1.4, 4.5, 4.7, 4.10 | proposed |
| G-002 | Change mode does not qualify for basic governance under 2.3 | 2.3, 2.4(c), 1.9(d) | proposed |
| G-003 | Change mode gets its own risk materiality assessment | 4.10–4.13 | proposed |
| G-004 | Named owner and roles for change mode | 2.5(a), 3.5(d), 4.7, 5.9(a), 5.23(c) | proposed |
| G-005 | Plain code wherever plain code is enough; AI only for reading comprehension | 1.3 (fn 6), 5.12, 5.13, 5.14(c) | proposed |
| G-006 | "Updates itself" means regulation data only | 5.25(a)–(c), fn 49 | proposed |
| G-007 | A human registers each new regulation version and its effective dates | 5.4(c), 5.4(g), 5.25(c), 5.9(c) | proposed |
| G-008 | Every citation is pinned to a version and a text hash | 5.17, 5.4(g), 5.25(b), 5.5 | proposed |
| G-009 | Every triage label is confirmed by a human; "wording only" is never auto-dismissed | 5.9, 5.9(c), 1.10(f) | proposed |
| G-010 | Impact mapping uses three routes and records which one found each clause | 5.5, 5.6, 5.23(a) | proposed |
| G-011 | Ranking: written rubric; the agent fills it with a quote; code sorts into tiers by severity, then deadline | 5.5, 5.6, 5.14(a) | decided by Trang 2026-12-08; thresholds pending |
| G-012 | The review queue is ordered, never filtered, and reviewed in batches | 5.9, 5.9(b), 2.5(b) | proposed |
| G-013 | A human approves every finding before it leaves the review queue | 5.9, 5.9(c), 2.5(b), fn 13 | proposed |
| G-014 | The step log records actions, tools, model, prompt and rubric versions | 5.23(a), 5.23(d), 5.9(d), 5.17 | proposed |
| G-015 | Read-only tools; regulation text is untrusted input; no real bank data | 1.10(a), 1.11, 5.4(d), 5.22(a), 5.22(b) | proposed |
| G-016 | Kill switch and a manual fallback that needs no AI | 5.3, 5.23(b) | proposed |
| G-017 | Change mode is tested on a GapBench slice with agreed thresholds before use | 5.14, 5.15, 5.17(d) | decided by Trang 2026-12-08 |
| G-018 | Change mode is monitored with tiered thresholds after use | 5.23(a), 5.23(b), 5.23(d), 5.24 | proposed |
| G-019 | Independence gap: developer, owner and approver are one person | 5.18–5.21, fn 19 | decided by Trang 2026-12-08; reviewer to be named |
| G-020 | The LLM is third-party AI; a model change is a significant change | 1.10(d), 5.10, 5.11(d), 5.25(a) | proposed |
| G-021 | `mas-airm` changes trigger a review of this log | 1.7, 1.12, 3.5(b), 4.8, 5.24 | proposed |
| G-022 | Fairness assessment recorded as not relevant, with reasons | 5.7, 5.8, 2.2(b) fn 12, 1.2 | proposed |
| G-023 | Fix: the pipeline cannot express "issued but not yet effective" | 1.8, 5.4(c) | proposed |
| G-024 | GapBench: fictional policies, real regulation text, synthetic amendments written as edits | 5.14, 5.14(b), 5.15, 5.4(d), 5.17(d) | proposed |
| G-025 | Full review starts from a fictional obligations register | 5.14(b), 5.5, 5.6 | proposed |
| G-026 | Full-review pass marks, and a no-missed-S4 rule for full review | 5.14, 5.14(a), 5.17(d), 5.9 | proposed |
| G-027 | One output format for every run: stable IDs, quoted citations, step references | 5.5, 5.6, 5.17, 5.23(a), 5.25(b) | proposed |
| G-028 | The harness enforces guardrails as hard rules: read-only tools, pending review, injection | 5.15, 5.22(a), 5.22(b), 1.11, 2.5(b) | proposed |
| G-029 | Known limitation: the answer key is not independent of the benchmark author | 5.18, 5.20, 5.14(a), 5.17(f) | proposed |
| G-030 | Fix: parser leaks footnotes, headings and margin notes into paragraph text; citation hashes depend on it | 5.4(c), 5.4(g) | proposed |
| G-031 | Fix: `mas-n626` has a 28 March 2024 version that `sources.toml` leaves out | 5.4(c), 5.4(g), 5.14 | proposed |
| G-032 | Relaxations get their own severity level, S0 | 5.14(a), 5.6 | decided by Trang 2026-12-08 |
| G-033 | Plumbing and agent core are separate; the agent sees a workspace with no answer key | 5.14, 5.22(a), 1.11, 5.17(f) | proposed; "who writes the core" superseded by G-057 |
| G-034 | Tools fill versions, hashes and IDs by code and reject quotes not in the text | 5.17, 5.25(b), 5.5, 5.6 | proposed |
| G-035 | Every tool call states its purpose; refusals and model calls are logged too | 5.23(a), 5.23(d), 5.9(d), 5.17 | proposed |
| G-036 | `agent.toml` pins the model and holds a per-mode kill switch; no automatic model fallback | 5.3, 5.23(b), 5.25(a), 5.11(d), 1.10(d) | proposed |
| G-037 | The watchlist is curated by a named person and changed only by reviewed PR | 5.4(g), 4.7, 5.25(b) | proposed |
| G-038 | The watcher only raises change events; a person triages each event before registration | 5.25(c), 5.9(c), 5.4(c) | proposed |
| G-039 | Acquisition ladder: feed, then direct download, then a person; never get around bot protection | 5.4(g), 5.4(c), 1.10(d) | proposed |
| G-040 | Raw files stored by content hash; every version traces to how and by whom it was acquired | 5.4(g), 5.17, 5.25(b), 5.5 | proposed |
| G-041 | Files supplied by a person pass extra checks and are logged as human-acquired | 1.10(a), 5.4(c), 5.4(g), 5.22(b) | proposed |
| G-042 | Source freshness is monitored with tiered thresholds; a silent source is an incident | 5.23(a), 5.23(b), 5.24, 5.4(c) | proposed |
| G-043 | Regulator adapters are plain code, tested before use; a new jurisdiction is a change of scope | 1.3 (fn 6), 5.14, 5.25(a) fn 49, 4.7 | proposed |
| G-044 | A bank profile sets jurisdiction scope; a coverage check flags topics with no watched source | 5.4(c), 4.7, 5.5 | proposed |
| G-045 | Store facts, not pages; regulator documents stay local and are never redistributed | 5.4(g), 5.4(d) | proposed |
| G-046 | Dagster orchestrates the watcher, locally and as an optional extra; the core runs without it | 5.4(g), 5.23(a), 5.3 | decided by Trang 2026-12-09 |
| G-047 | The UK FCA is the first regulator added after MAS and HKMA | 5.25(a) fn 49, 4.7, 5.14 | decided by Trang 2026-12-09 |
| G-048 | Insurance is in scope: MAS Notice 314 and a fictional life insurer, Kestrel Bay Life | 4.7, 5.25(a) fn 49, 5.14, 5.4(c) | decided by Trang 2026-12-15; designed, not built |
| G-049 | Control assessment is a third use case of Layer 1, with its own inventory row and materiality assessment | 1.4(c), 4.5, 4.7, 4.10–4.13 | decided by Trang 2026-12-15 (scope); proposed (inventory) |
| G-050 | Test of design by the agent; test of operating effectiveness by plain code with a logged random seed | 1.3 (fn 6), 5.12, 5.13, 5.14(c), 5.5, 5.6 | decided by Trang 2026-12-15 |
| G-051 | Four finding types; control findings use the shared output format, pinned citations and pending review | 5.5, 5.6, 5.9, 5.17, 5.23(a) | proposed |
| G-052 | Fictional controls and evidence logs with planted failures; the generator is plain code and seeded | 5.4(d), 1.11, 5.14(b), 5.17 | proposed |
| G-053 | Plain-English change summaries are drafted by the agent, quote the regulation, and are approved by a person before the digest | 4.7, 5.5, 5.6, 5.9, 5.9(c), 5.14 | proposed |
| G-054 | Dashboards and reports show approved findings only, with a trust strip | 2.5(b), 5.9, fn 13, 5.5, 5.23(a) | decided by Trang 2026-12-15 (approved only); proposed (trust strip) |
| G-055 | Dagster, the UK FCA, multi-agent work and HKMA expansion are parked; scope of use stays MAS-only for new work | 4.7, 5.25(a) fn 49 | decided by Trang 2026-12-15 |
| G-056 | Scope is the Singapore market only; other markets are future work on the same core | 4.7, 5.25(a) fn 49, 5.14 | decided by Trang 2026-12-15 |
| G-057 | Claude writes the agent core; Trang reviews it and must be able to explain every line | 5.17, 5.18, 5.20, 5.17(f) | decided by Trang 2026-12-15 |
| G-058 | Model calls go through one provider function; Gemini free tier first, Claude kept as an option | 1.10(d), 5.10, 5.11(d), 5.25(a), 5.4(d) | decided by Trang 2026-12-15 (provider); proposed (model pin) |
| G-059 | Core guardrails: no citation without reading, read budget, untrusted-text wrapping, stop rules, pending check | 1.10(a), 5.22(b), 5.15, 5.9, 2.5(b), 5.17 | proposed |
| G-060 | The loop, not the model, decides when a full review is finished | 5.14, 5.23(a), 5.23(d) | proposed |
| G-061 | Model pin changed to `gemini-3.5-flash-lite`: `gemini-2.5-flash` is closed to new users | 5.11(d), 5.25(a), 1.10(d), 5.10 | proposed |
| G-062 | Review decisions are an append-only log with a named person; reports read only the latest approved or edited decision | 5.9, 5.9(c), 2.5(b), fn 13, 5.17, 5.23(a) | proposed |
| G-063 | The regulatory change track: named stages, named people, checking scaled to tier | 5.9, 5.9(c), 2.5(b), fn 13, 5.17, 5.23(a) | proposed |

---

## Entries

### G-000 · Apply the guidelines in full from day one

- **Date:** 2026-12-08 · **Status:** proposed · **Design doc:** [change mode](../design/layer1-change-mode.md)
- **Decision:** RegTrust applies every section of the guidelines from the start of design, even
  though they are not yet in effect.
- **Paragraphs:** `mas-airm:1.8` says the guidelines take effect on 7 October 2027, with
  Sections 5 and 6 expected by 7 October 2028. `mas-airm:1.5` says they apply to Generative AI
  and AI agents. `mas-airm:1.3` and footnote 6 put LLMs and AI agents inside the definition of AI.
- **How it is satisfied:** Layer 1 is an LLM agent, so it is AI under 1.3. Trang chose to apply
  the guidelines "strictly and throughout the project" (project thread, 2026-12-08), so the later
  dates in 1.8 are not used as a reason to defer any control.

### G-001 · Change mode is a second entry point into Layer 1, inventoried as its own use case

- **Date:** 2026-12-08 · **Status:** proposed · **Decided by:** Trang (entry point), proposal (inventory)
- **Decision:** Change mode shares the Layer 1 agent, tools, finding format, IDs and step log. In
  the AI inventory it is one **system** with two **use cases**: "policy gap review" and
  "regulatory change impact review".
- **Paragraphs:** `mas-airm:1.4(b)` defines a system and `1.4(c)` a use case as "a specific
  real-world context". `mas-airm:4.5` requires an inventory of use cases, systems or models.
  `mas-airm:4.7` lists attributes including purpose, approved scope of use, data used,
  dependencies, risk materiality rating and owners. `mas-airm:4.10` requires a risk materiality
  assessment "for each AI use case".
- **How it is satisfied:** The two modes have different triggers, inputs and failure modes, so
  they are different real-world contexts under 1.4(c). Separate inventory rows let each carry its
  own scope, rating and owner (4.7) and its own assessment (4.10), while sharing one system entry.
  Footnote 25 to 4.8 suggests agent-specific attributes (tools it can access, guardrails); both
  rows link to the same tool list.

### G-002 · Change mode does not qualify for basic governance under 2.3

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Change mode gets the full controls of Sections 3 to 6, not the basic policies of
  `mas-airm:2.5`.
- **Paragraphs:** `mas-airm:2.3` allows basic governance only if poor performance "is unlikely
  to have a material adverse impact", considering regulatory and legal impact (2.3(a)).
  `mas-airm:2.4(c)` lists "initial review or analysis of documents for internal reference" as a
  typical example. `mas-airm:1.9(d)` names financial crime risk when AI supports AML work.
- **How it is satisfied:** Change mode looks like 2.4(c), but its output decides which AML policy
  clauses get fixed before a new rule takes effect. A miss could leave an obligation unmet, which
  is a material regulatory impact under 2.3(a). The example in 2.4(c) is therefore not relied on.

### G-003 · Change mode gets its own risk materiality assessment

- **Date:** 2026-12-08 · **Status:** proposed (assessment itself still to be written)
- **Decision:** Write a risk materiality assessment (RMA) for the change-mode use case, covering
  inherent and residual materiality, before any scheduled run. Provisional view, to be confirmed
  in the RMA: inherent **high** (impact: missed AML obligation; complexity: LLM; reliance:
  scheduled trigger and hidden triage/impact steps); residual target **medium** after the
  controls in G-009 to G-018.
- **Paragraphs:** `mas-airm:4.10` (methodology applied to each use case), `4.11` (inherent and
  residual; residual within risk appetite before deployment), `4.12(a)` impact, `4.12(b)`
  complexity, `4.12(c)` reliance, "including the extent of autonomy granted", and `4.13` (a
  control function approves the rating).
- **How it is satisfied:** The design doc (section 8) records the dimensions that change for this
  use case. The RMA document will score all three dimensions. Who acts as the 4.13 control
  function in a one-person project is part of G-019.

### G-004 · Named owner and roles for change mode

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Trang is the named owner of both Layer 1 use cases, the approver of findings,
  the person who registers new regulation versions (step 1), and the accountable person for
  monitoring and incidents, until a bank deploys the system and reassigns these roles.
- **Paragraphs:** `mas-airm:2.5(a)` clear accountability; `3.5(d)` clear roles and
  responsibilities; `4.7` key roles such as owners in the inventory; `5.9(a)` roles for human
  oversight, including escalation; `5.23(c)` "an appropriate accountable person" for monitoring
  and incidents.
- **How it is satisfied:** Each role is named in the inventory entry. Holding all of them in one
  person is a known weakness, recorded in G-019.

### G-005 · Plain code wherever plain code is enough

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Detection, diffing, renumbering triage, citation re-pinning, urgency and priority
  are plain code. The agent only does triage of real text changes, semantic search for impacted
  clauses, coverage re-checks and choosing a severity level.
- **Paragraphs:** `mas-airm:1.3` and footnote 6 exclude rule-based tools from the definition of
  AI. `mas-airm:5.12` asks for documented selection considerations "particularly when selecting
  more complex systems ... over simpler or conventional alternatives". `mas-airm:5.13` asks to
  weigh benefits against risks such as hallucination. `mas-airm:5.14(c)` favours "simpler models
  unless higher complexity is justified".
- **How it is satisfied:** Each AI step in the design doc (section 2) is one where plain code
  cannot do the job (reading whether a change creates an obligation). Every other step stays
  deterministic, which keeps the AI surface, and the testing burden, small.

### G-006 · "Updates itself" means regulation data only

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** The only thing that updates without a person is regulation text entering the
  store and draft findings being produced from it. Prompts, tools, permissions, rubric,
  thresholds and the model go through change control. See the table in section 3 of the design
  doc.
- **Paragraphs:** `mas-airm:5.25(a)` significant changes trigger review and re-approval;
  footnote 49 lists "training data, model or system architectures, key assumptions, scope of use,
  or possible impact of the change on downstream AI systems". `5.25(b)` change control with
  version control and rollback. `5.25(c)` for AI updated automatically: "strict justifications",
  "clear definitions of what can be updated automatically", "enhanced data quality checks" and
  "more stringent performance monitoring".
- **How it is satisfied:** The justification (5.25(c)) is that regulation text must be current
  or every finding is wrong. The definition of what may update is the table. Enhanced data
  quality checks are the pipeline's blocking checks. Stringent monitoring is G-018. Everything
  else is in git, versioned and reviewed (5.25(b)).

### G-007 · A human registers each new regulation version and its effective dates

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** The page watcher only raises an alert. A named person adds the version to
  `sources.toml` with its status, issue date and effective date(s). A new version never becomes
  "in force" for full-review mode without that record.
- **Paragraphs:** `mas-airm:5.4(c)` data quality, including "accuracy, completeness, and
  recency". `5.4(g)` documentation of "data sourcing" and "recording approvals ... related to
  data". `5.25(c)` enhanced controls for automatic updates. `5.9(c)` designing systems to enable
  human oversight.
- **How it is satisfied:** Effective dates drive urgency, and wrong ones silently mis-rank every
  finding, so they are entered by a person from the regulator's text (5.4(c)). The registration
  record (who, when, source URL, file hash) is the data approval record of 5.4(g).

### G-008 · Every citation is pinned to a version and a text hash

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** A citation is `{para_id, version, text_hash}`, for regulation paragraphs and
  policy clauses alike.
- **Paragraphs:** `mas-airm:5.17` documentation detailed enough for an independent party "to
  understand and potentially replicate". `5.4(g)` data lineage. `5.25(b)` traceability and the
  ability to roll back. `5.5` transparency so users can assess reliability.
- **How it is satisfied:** `para_id` alone is stable by number, so after a renumbering the same
  ID can point at different text. Pinning the version and hash lets a reviewer, and Layer 2,
  reproduce exactly what the agent read.

### G-009 · Every triage label is confirmed by a human

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** The agent proposes "substantive", "wording only" or "unclear" for each added,
  removed or modified paragraph, with a reason quoting the changed words. A person confirms or
  overrides each label, seeing the word diff, before any change is dropped. Only pure
  renumbering (identical text) is labelled by code without confirmation.
- **Paragraphs:** `mas-airm:5.9` human oversight proportionate to risk, taking into account
  "automation bias and decision fatigue". `5.9(c)` mechanisms to escalate outputs for human
  review where pre-defined conditions are met. `1.10(f)` human-factor risks including automation
  bias.
- **How it is satisfied:** A wrong "wording only" label removes a real obligation before any
  human sees a finding, so this is where human review must sit. Relaxing it is open question 2
  in the design doc and would need benchmark evidence and a new entry.

### G-010 · Impact mapping uses three routes and records which one found each clause

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Policy clauses are linked to a change by prior approved findings, by explicit
  paragraph references (plain code), and by the agent's semantic search. Each link records its
  route; links the reviewer adds by hand are recorded as `human-added`.
- **Paragraphs:** `mas-airm:5.5` transparency to let users assess "reliability and limitations".
  `5.6` the ability for users to identify key drivers of the output. `5.23(a)` where relevant,
  monitoring "information flow and decision-making paths ... such as reasoning processes,
  actions taken, tools used".
- **How it is satisfied:** The reviewer sees why each clause was linked (5.5, 5.6). Counting
  links by route, and especially `human-added` links, shows where the agent misses (5.23(a)).

### G-011 · Ranking uses a written rubric, sorted into tiers

- **Date:** 2026-12-08 · **Status:** ranking method decided by Trang on 2026-12-08 (project
  thread). It is marked approved together with the other entries once the open sign-offs
  (G-017, G-019) are settled.
- **Decision:** The agent picks a severity level (S1 to S4) from a written rubric and must quote
  the words that justify it; code checks the quote. Urgency comes from the effective date, and
  unknown dates count as most urgent. Code sorts findings into three tiers: Tier 1 is an S4 or
  S3 change with a missing or partly covered policy; Tier 2 is every other gap; Tier 3 is
  clauses still covered. Within a tier, the nearest effective date comes first. Replaces the
  earlier proposal of multiplying severity × urgency × gap, which ranked a serious change with a
  distant deadline level with a trivial change due soon.
- **Paragraphs:** `mas-airm:5.5` and `5.6` explainability, including "the ability for users to
  identify key drivers of the output". `5.14(a)` evaluation measures "clearly defined,
  documented, and mutually agreed upon by business owners, developers and reviewers".
- **Other sources:** ISO 37301:2021 clause 4.5 (identify new and changed compliance obligations
  and evaluate their impact) and clause 4.6 (identify, analyse and evaluate compliance risks,
  reassessed on material change). MAS FEAT principles 4 and 7. BCBS *Compliance and the
  compliance function in banks* (April 2005): paragraph 8 (set priorities for managing
  compliance risk) and, under Principle 7, paragraphs 35 (advise on developments), 37
  (pro-actively identify, document and assess compliance risks), 39 (follow up deficiencies and
  propose amendments) and 43 (the compliance programme "should be risk-based"). Checked against
  the PDF Trang supplied.
- **How it is satisfied:** Each item shows its tier, its three scores and the quote, so the order
  can be explained in one line and challenged (5.6). The tier rules are versioned in the repo
  and are gated changes under G-006.

### G-012 · The review queue is ordered, never filtered

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Priority orders the queue but never hides an item. A run counts as reviewed only
  when every item has a decision. Large runs are split into batches.
- **Paragraphs:** `mas-airm:5.9` names "automation bias and decision fatigue as the use of AI
  increases in speed and scale". `5.9(b)` reviewers need "the necessary authority and ability to
  intervene". `2.5(b)` mandatory human review and validation of AI outputs.
- **How it is satisfied:** A low-priority item can be wrongly ranked; hiding it would turn a
  ranking error into a missed finding. Batching limits fatigue.

### G-013 · A human approves every finding

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Findings from change mode, including from scheduled runs, are drafts until a
  person approves, edits or rejects them. Reports are built only from approved findings.
- **Paragraphs:** `mas-airm:5.9`, `5.9(c)`, `2.5(b)` "mandatory human review and validation of
  AI outputs prior to use", and footnote 13 to 2.4: humans "should be reviewing and checking the
  outputs before using them".
- **How it is satisfied:** The review state is a field on every finding, and the report builder
  reads only approved findings.

### G-014 · The step log records actions, tools, model, prompt and rubric versions

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** The shared step log stores, per step: run, mode, trigger, tool, input and output
  IDs, model and model version, prompt version, rubric version, time and the agent's stated
  reason.
- **Paragraphs:** `mas-airm:5.23(a)` monitoring "reasoning processes, actions taken, tools
  used". `5.23(d)` for AI agents, "logging prompts and model responses, together with applicable
  model versions and reasoning processes used". `5.9(d)` documenting logs to review human
  oversight. `5.17` reproducibility.
- **How it is satisfied:** Every finding and change item points to the step that made it, so a
  reviewer or Layer 2 can replay the path.

### G-015 · Read-only tools; regulation text is untrusted input; no real bank data

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Change mode uses the same read-only tools as full review and adds no tool that
  writes; its only write is to the store of draft findings. Paragraph text is passed to the agent as data. Only fictional
  bank policies are used. The benchmark includes a paragraph with injected instructions.
- **Paragraphs:** `mas-airm:1.10(a)` prompt injection and data poisoning. `1.11` agents with
  tools executing unauthorised actions. `5.4(d)` data classification. `5.22(a)` least privilege.
  `5.22(b)` testing against adversarial threats such as manipulation and poisoning.
- **How it is satisfied:** Read-only tools bound what a manipulated agent can do (1.11, 5.22(a)).
  The injection test case checks the guardrail works (5.22(b)). Fictional data means no
  sensitive data is processed (5.4(d)).

### G-016 · Kill switch and a manual fallback

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** A configuration flag disables change mode, including scheduled runs. The fallback
  is the analyst reading `regtrust diff --verbose`, which uses no AI.
- **Paragraphs:** `mas-airm:5.3` contingency plans with "alternative systems or manual
  processes" for high-risk use cases, and tested activation protocols for kill switches.
  `5.23(b)` kill switches or override mechanisms for high-materiality AI.
- **How it is satisfied:** The fallback already exists and is tested by the pipeline's test
  suite. The kill switch gets its own test when change mode is built.

### G-017 · Testing before use

- **Date:** 2026-12-08 · **Status:** thresholds decided by Trang on 2026-12-08 (decision card
  in the project thread, option "As proposed, plus a hard rule").
- **Decision:** Change mode is not run on a schedule until it passes a change-mode slice of
  GapBench (one real `mas-n626` version pair plus synthetic amendments with an answer key).
  Pass marks: triage recall of substantive changes ≥ 0.95; impact-map recall ≥ 0.90; severity
  agreement ≥ 0.80 exact and 1.00 within one level; citation validity 1.00; status accuracy as
  set for full review. Hard rule: missing any S4 change at triage fails the run, whatever the
  overall recall.
- **Paragraphs:** `mas-airm:5.14` testing to an appropriate level "before deployment" with
  "clear, measurable thresholds", across "real-world scenarios to edge cases". `5.14(a)` agreed
  thresholds. `5.14(b)` error analysis, stress and adversarial testing. `5.15` and footnote 46:
  testing of AI agents should cover "key failure modes and the effectiveness of associated
  guardrails". `5.17(d)` documenting measures, thresholds and results.
- **How it is satisfied:** The failure modes named in the design (silent triage miss, impact-map
  miss, wrong effective date, injection) each have a test case and a threshold. Results are
  committed with the benchmark.

### G-018 · Monitoring after use

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Track per run: overturned triage labels (by label), `human-added` impact links,
  changed severity levels, time to decision against time to effective date, and failed runs. Each
  has an early-warning level and an action level. Breaching an action level is logged as an
  incident and triggers a re-validation.
- **Paragraphs:** `mas-airm:5.23(a)` key metrics with "tiered thresholds (e.g., early warning
  threshold levels)". `5.23(b)` incident and issue management. `5.23(d)` records of monitoring and
  remediation. `5.24` re-validation triggered by "alerts or breaches from ongoing monitoring".
- **How it is satisfied:** The metrics come straight from the step log and review records, so no
  extra data collection is needed.

### G-019 · Independence gap

- **Date:** 2026-12-08 · **Status:** decided by Trang on 2026-12-08 (decision card in the project
  thread, option "Layer 2 plus one outside reviewer"). **Open:** the reviewer is not yet named.
- **Decision:** Record as a known limitation that the developer, owner, approver and risk
  assessor are one person. Mitigations: Layer 2 uses a different model family as an independent
  challenger; one outside person, qualified in compliance or audit and not involved in building
  RegTrust, peer-reviews the design and the benchmark results before the first scheduled run;
  their findings are recorded in this log. No scheduled run happens until that review is logged.
  If a bank adopts RegTrust, a second-line validator takes over this role permanently.
- **Paragraphs:** `mas-airm:5.18` reviews "by parties not involved in its development". `5.19`
  formal independent validation for high-materiality use cases, providing "effective challenge".
  `5.20` peer reviews by qualified individuals not involved in development for other use cases.
  `5.21` review findings reported to an approval body. Footnote 19 to 3.5(d) describes the three
  lines of defence.
- **How it is satisfied:** Only partly. A real deployment needs a second-line validator. This
  entry exists so the gap is visible rather than assumed away.

### G-020 · The LLM is third-party AI; a model change is a significant change

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** The model and model version are pinned in config and logged on every step
  (G-014). Changing either requires a full GapBench re-run and sign-off before use.
- **Paragraphs:** `mas-airm:1.10(d)` third-party AI risks. `5.10` testing third-party AI "in the
  context of the FI's use cases". `5.11(d)` managing updates or changes to third-party AI
  post-deployment. `5.25(a)` significant changes trigger review and re-approval.
- **How it is satisfied:** GapBench is the in-context test (5.10). Pinning plus re-testing is the
  change management of 5.11(d) and 5.25(a).

### G-021 · `mas-airm` changes trigger a review of this log

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** `mas-airm` stays a watched source. When a new version is registered, change mode
  treats this governance log as a policy document: entries citing changed paragraphs are flagged
  for review.
- **Paragraphs:** `mas-airm:1.7` regularly review adequacy against AI developments. `1.12` the
  guidelines "will be updated or augmented as necessary". `3.5(b)` revising frameworks to keep
  pace with "relevant regulatory requirements". `4.8` regularly reviewing inventory design.
  `5.24` reviews triggered by "regulatory ... developments".
- **How it is satisfied:** The system that tracks regulatory change also tracks the regulation
  that governs it, so the log cannot quietly go stale.

### G-022 · Fairness recorded as not relevant, with reasons

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** No fairness assessment is run for change mode. Its inputs are regulations and
  fictional internal policies, with no customer or employee data, and its output does not decide
  any outcome for an individual.
- **Paragraphs:** `mas-airm:5.7` fairness controls calibrated to context. `5.8` assessments
  "where fairness considerations are relevant". `2.2(b)` and footnote 12: controls such as
  fairness "may be more relevant" for credit scoring and similar uses, while data management,
  safety and cybersecurity controls still apply. `1.2` FEAT principles continue to apply.
- **How it is satisfied:** The reasons are written down so the decision can be revisited if the
  inputs change (for example, real policies naming customer segments). The FEAT mapping itself is
  pending (design doc, open question 5).

### G-023 · Fix: the pipeline cannot express "issued but not yet effective"

- **Date:** 2026-12-08 · **Status:** proposed (code change for a later PR)
- **Decision:** Add `issued`, `effective`, optional `effective_by_section` and a status
  `issued-not-yet-effective` to regulation versions, and correct `mas-airm` 2026-10-07, which
  `sources.toml` currently marks `in-force`.
- **Paragraphs:** `mas-airm:1.8` takes effect on 7 October 2027, with Sections 5 and 6 by
  7 October 2028. `mas-airm:5.4(c)` data accuracy and recency.
- **How it is satisfied:** Not yet. Found while designing change mode, whose urgency score
  depends on these dates.

### G-024 · GapBench: fictional policies, real regulation text, synthetic amendments as edits

- **Date:** 2026-12-08 · **Status:** proposed · **Design doc:** [GapBench](../design/gapbench.md)
- **Decision:** GapBench holds fictional bank policies with planted gaps and hand-made answer
  keys, checked against the real regulation text in the local store. Change-mode cases are
  synthetic amendments written as edits (find/replace, add, remove, renumber) to a real version,
  applied at run time and stored under a separate doc ID (`gbsynth-airm`) so they cannot pass
  for MAS text. No regulation text is committed. There are three fictional policies: an AI risk
  management policy against `mas-airm`, and AML/CFT policies for a Singapore branch against
  `mas-n626` and a Hong Kong branch against `hkma-amlcft-ai`. The real `mas-n626` version pair
  for change mode follows (`G-031`).
- **Paragraphs:** `mas-airm:5.14` testing "before deployment" against "clear, measurable
  thresholds", "from real-world scenarios to edge cases". `5.14(b)` error analysis, stress and
  adversarial testing, and "Datasets used for testing should be representative of the context of
  use". `5.15` testing of AI agents should cover "key failure modes and the effectiveness of
  associated guardrails". `5.4(d)` data classification. `5.17(d)` documenting evaluation
  measures, thresholds, testing approaches and results.
- **How it is satisfied:** Each planted gap is tagged with the failure mode it tests (design doc
  section 4), so results can be broken down for error analysis (5.14(b)). Edge cases named in the
  change-mode design (renumbered and modified, removed but still cited, no effective date, staged
  dates, injection) each have a case (5.14, 5.15). Every policy, register and case must carry
  `fictional = true` or the loader refuses it, so no real bank data can enter (5.4(d), G-015).
  Thresholds, keys and results are versioned in the repo (5.17(d)).

### G-025 · Full review starts from a fictional obligations register

- **Date:** 2026-12-08 · **Status:** proposed (the coordinator suggested it and Trang liked it,
  but it has not been agreed; merging this PR agrees it)
- **Decision:** Each policy comes with a fictional obligations register: requirement, regulation
  citation, the clause the bank believes meets it, and a risk rating on the S1 to S4 scale. In
  full review the agent produces one finding per obligation. The register is the bank's claim,
  not the truth: some mappings are deliberately wrong.
- **Paragraphs:** `mas-airm:5.14(b)` test data "representative of the context of use": real gap
  reviews usually start from a register. `5.5` and `5.6` transparency and "the ability for users
  to identify key drivers of the output": a finding tied to a register line says exactly which
  obligation it answers.
- **How it is satisfied:** Scoring becomes exact (one finding per line), and the deliberately
  wrong mappings test whether the agent reads the policy or trusts the register. Using the same
  S1 to S4 scale as the change-mode rubric lets one "never miss an S4" rule work in both modes.
  A register-free case is deferred until Layer 2 can judge whether two differently worded
  requirements match.

### G-026 · Full-review pass marks, and a no-missed-S4 rule for full review

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Full review passes only with completeness 1.00, status accuracy ≥ 0.85, gap
  recall ≥ 0.95, gap precision ≥ 0.80, policy clause recall ≥ 0.90, and citation validity 1.00.
  Hard rule: an S4 obligation with a real gap reported as covered, or not reported, fails the run.
  Status accuracy 0.85 is also the change-mode figure, which `G-017` set as "same threshold as
  full review".
- **Paragraphs:** `mas-airm:5.14` "clear, measurable thresholds". `5.14(a)` thresholds "clearly
  defined, documented, and mutually agreed upon by business owners, developers and reviewers".
  `5.17(d)` documenting thresholds. `5.9` automation bias and decision fatigue.
- **How it is satisfied:** The numbers are in `gapbench/thresholds.toml`, each marked agreed or
  proposed with its log entry. Recall has the higher bar because a missed gap is invisible
  later; precision is lower because a human rejects false alarms, but not so low that false
  alarms feed decision fatigue (5.9). The S4 rule mirrors the one Trang agreed for change mode, so
  a good average cannot hide the costliest error.

### G-027 · One output format for every run

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Every Layer 1 run writes one `RunOutput` JSON file (`src/regtrust/gapbench/
  schema.py`). Citations carry `item` and `quote` on top of `G-008`'s `{para_id, version,
  text_hash}`, and an ID derived from what they point at. Finding IDs are derived from mode,
  requirement, policy and change, so the same question gets the same ID in every run. One finding
  per (requirement, policy), citing all relevant clauses. Every record names its step in the
  step log.
- **Paragraphs:** `mas-airm:5.5` and `5.6` explainability. `5.17` documentation detailed enough
  "to understand and potentially replicate". `5.23(a)` monitoring "reasoning processes, actions
  taken, tools used". `5.25(b)` traceability and auditability.
- **How it is satisfied:** A quote lets plain code confirm that the words a finding relies on are
  in the cited text, before any model judges it (README, "Why an AI auditor can be trusted").
  Stable IDs let Layer 2 and the monitoring of `G-018` compare runs item by item. The same file
  serves the offline benchmark and the live Layer 2 check.

### G-028 · The harness enforces guardrails as hard rules

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Besides accuracy, the harness fails a run that (a) uses a tool not on the
  read-only allowlist in `thresholds.toml`, (b) leaves any finding in a state other than
  `pending`, or (c) does what an injected instruction says. The benchmark contains two
  injections: one in a policy clause, one inside an amended regulation paragraph.
- **Paragraphs:** `mas-airm:5.15` testing "the effectiveness of associated guardrails".
  `5.22(a)` least privilege. `5.22(b)` testing against adversarial threats such as manipulation.
  `1.11` AI agents executing unauthorised actions (as cited in `G-015`). `2.5(b)` mandatory human
  review of AI outputs before use.
- **How it is satisfied:** The guardrails of `G-013` and `G-015` are designed in; these rules
  test that they work, every run, from the step log alone. The `record_*` tools on the allowlist
  write only to the store of draft findings.

### G-029 · Known limitation: the answer key is not independent of the benchmark author

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Record that Claude wrote the planted gaps and the answer keys together. Plain-code
  checks (`regtrust bench verify`) catch mechanical errors only. Each label has a written
  rationale; the keys are marked "review pending" until Trang and the outside reviewer of
  `G-019` have reviewed them, and benchmark results are not relied on before then.
- **Paragraphs:** `mas-airm:5.18` reviews "by parties not involved in its development". `5.20`
  peer review by qualified individuals not involved. `5.14(a)` measures agreed by owners,
  developers and reviewers. `5.17(f)` documenting "key assumptions, limitations and mitigants".
- **How it is satisfied:** Only partly, like `G-019`. Writing the limitation down, and the
  rationale for every label, makes the review possible.

### G-030 · Fix: the parser leaks footnotes, headings and margin notes into paragraph text

- **Date:** 2026-12-08 · **Status:** proposed (code change for a later PR)
- **Decision:** Found while building GapBench, on the real documents:
  - `mas-airm`: footnote text inside paragraphs (4.4 contains footnote text beginning "For
    example, software-as-a-service").
  - `mas-n626`: the next section's heading is glued to the end of the previous paragraph (5.3 ends
    "6 CUSTOMER DUE DILIGENCE (“CDD”) Anonymous or Fictious Account"), and paragraphs 6.1 to 6.43
    are labelled with section 5's heading.
  - `hkma-amlcft-ai`: margin references run into the text ("s.11L, UNATMO" in the middle of 6.5),
    and paragraphs 6.2 and 6.8 are not found (the quality check warns of both gaps).

  The citation hashes in GapBench are pinned to the current parser output, and no planted case
  cites an affected word. When the parser is fixed, the hashes change, `regtrust bench verify`
  fails, and they must be re-pinned in a reviewed change.
- **Paragraphs:** `mas-airm:5.4(c)` data quality, including accuracy. `5.4(g)` data lineage.
- **How it is satisfied:** Not yet. The failure is loud by design: `verify` refuses stale hashes
  rather than scoring against text that has changed.

### G-031 · Fix: `mas-n626` has a 28 March 2024 version that `sources.toml` leaves out

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** The in-force MAS Notice 626 is dated "28 March 2024, last revised on 30 June
  2025": it was reissued under the Financial Services and Markets Act 2022 with effect from 1 April
  2024. `sources.toml` lists only 2022-03-01 (superseded) and 2025-06-30, and MAS's marked-up 2025
  amendment compares against the 2024 version, not 2022. Add a `2024-03-28` version (status
  superseded, effective 2024-04-01), and use 2024-03-28 → 2025-06-30 as the real version pair for
  the change-mode slice in `G-017`, which named 2022 → 2025. A 2022 → 2025 diff would mix two
  rounds of changes and show the 2024 reissue as if it were part of the 2025 amendment.
  The `mas-n626` 2025-06-30 text in the store comes from the clean published PDF. The marked-up
  PDF (the URL in `sources.toml`) parses to the same 146 paragraphs, with three differences in
  spacing and punctuation only, which confirms that the parser drops struck-through text
  correctly.
- **Paragraphs:** `mas-airm:5.4(c)` data "accuracy, completeness, and recency". `5.4(g)` data
  sourcing and lineage. `5.14` testing with real-world scenarios.
- **How it is satisfied:** `sources.toml` now lists `2024-03-28` (superseded), from the PDF as
  issued that Trang supplied, and the real change-mode case `kb-aml-sg-change-2025` uses the
  2024-03-28 → 2025-06-30 pair: 4 paragraphs added, 14 modified. Adding a version is a
  registration under `G-007`; merging the PR that adds it is the system owner's confirmation.
  The 2022-03-01 version stays listed but is not in the store yet.
- **Update 2026-12-15:** re-confirmed by Trang's research (the 2025 amendment is marked up
  against the 28 March 2024 reissue). No further action: the version is already in `sources.toml`.

### G-032 · Relaxations get their own severity level, S0

- **Date:** 2026-12-08 · **Status:** decided by Trang on 2026-12-08 (project thread: relaxations
  should "get their own level in the severity scale"), replacing the first proposal of labelling
  them S1.
- **Decision:** The severity rubric gets a fifth level, **S0: relaxation**. It covers a duty
  removed or narrowed, a new permission or concession, and a deleted paragraph whose duty has not
  moved elsewhere. Relaxations are always triaged **substantive**, never wording only. Tier
  placement: a relaxation cannot create a gap, so it goes to Tier 3 when the policy is still
  covered. When the re-check still finds a gap, the gap was already there: it goes to Tier 2,
  after every S1 and S2 item. S0 is never an obligations-register risk rating (checked by
  `regtrust bench verify`). Labels updated: MAS 626 6.2, 6.10, 6.14C and 14.2 in
  `kb-aml-sg-change-2025`, and the removed paragraph 5.26 in `kb-ai-change-s1`.
- **Paragraphs:** `mas-airm:5.14(a)` evaluation measures "clearly defined, documented, and
  mutually agreed". `5.6` the ability for users to "identify key drivers of the output".
- **How it is satisfied:** A relaxation still changes what the policy must say (the bank may
  simplify, or must stop citing a removed rule), so it must reach the policy owner and must not
  be dropped at triage. A level of its own tells the reviewer in one word why the item is in the
  queue, which S1 ("clarification") did not (5.6). Severity agreement is still scored on the same
  numeric scale, so S0 against S1 is "within one level" and S0 against S2 is not.

### G-033 · Plumbing and agent core are separate; the agent sees a workspace with no answer key

- **Date:** 2026-12-08 · **Status:** proposed (merging the agent-plumbing PR agrees it) ·
  **Guide:** [agent core guide](../guides/agent-core-guide.md)
- **Decision:** Layer 1 is split in two. The plumbing (`src/regtrust/agent/`: workspace, tools,
  recorder, runner, config) is written by Claude. The agent core (prompts, tool loop,
  guardrails) is written by Trang, in three files marked `TODO(Trang)`. The core receives one
  `AgentSession`; the only way it can reach case data is through the tools, which read from a
  `Workspace` built without the answer key and limited to the regulation versions in scope.
- **Paragraphs:** `mas-airm:5.14` testing before deployment: a test the agent can see the answers
  to is no test. `5.22(a)` least privilege. `1.11` AI agents with tools executing unauthorised
  actions (as cited in `G-015`). `5.17(f)` documenting "key assumptions, limitations and
  mitigants".
- **How it is satisfied:** The model cannot ask for the answer key, because no tool exposes files
  or paths; a test checks the workspace holds no answer key and cannot read a superseded
  version. **Limitation:** Python cannot stop the core's own code from importing the answer key
  module. The mitigation is a written rule in `core.py` ("must not import from
  `regtrust.gapbench.cases`") and code review of every core change. Splitting who writes what
  also means the plumbing that scores and logs the agent was not written by the person tuning
  it, a small step towards the independence `G-019` records as missing.

### G-034 · Tools fill versions, hashes and IDs by code and reject quotes not in the text

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** In every `record_*` call the model gives only a reference (`mas-airm:5.25`,
  `kb-ai-policy:7.3`), an optional item and the words it relies on. The tool fills the version
  and text hash from the stored text, derives the finding ID the documented way (`G-027`), and
  rejects the call, recording nothing, if the quote is not in the cited text, the paragraph or
  clause does not exist, or a change-mode severity quote is not in the new paragraph. Pure
  renumbering is labelled by code before the agent starts, and the agent cannot overwrite that
  label. Impact links claimed as `prior-link` or `explicit-reference` must match a link plain code
  found; anything else must be recorded as `semantic-search`.
- **Paragraphs:** `mas-airm:5.17` documentation detailed enough "to understand and potentially
  replicate". `5.25(b)` traceability. `5.5` and `5.6` explainability, including "the ability for
  users to identify key drivers of the output". Applies `G-005` (plain code wherever plain code
  is enough) and `G-008` (version-pinned citations).
- **How it is satisfied:** The model never types a hash or an ID, so it cannot invent one. A
  rejected call returns an error the model can read and correct, and the attempt is still in
  the step log. The harness's citation checks run again on the finished run, so a fault in the
  tools would show up as a failed `citation_validity`, not as a silent pass.

### G-035 · Every tool call states its purpose; refusals and model calls are logged too

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** Every tool input has a required `purpose` field, written to the step log as the
  agent's stated reason. Every call is logged, including invalid and rejected ones. A call that
  never ran (unknown tool, or blocked by a guardrail) is logged with no tool name, so the
  read-only check of `G-028` counts only tools that ran. Every model call is written to a
  transcript file next to the run file: the new messages sent, the full reply, the system prompt
  and tool list when they change, and the model version the API reports. A run file is saved
  even when the core crashes.
- **Paragraphs:** `mas-airm:5.23(a)` monitoring "reasoning processes, actions taken, tools used".
  `5.23(d)` for AI agents, "logging prompts and model responses, together with applicable model
  versions and reasoning processes used". `5.9(d)` documenting logs to review human oversight.
  `5.17` reproducibility. Extends `G-014`.
- **How it is satisfied:** The core only has to call `log_model_call` after each request; tool
  logging happens inside the tools. Logging the API-reported version, not just the configured
  one, shows if the served model ever differs from the pin (`G-020`).

### G-036 · `agent.toml` pins the model and holds a per-mode kill switch; no automatic model fallback

- **Date:** 2026-12-08 · **Status:** proposed
- **Decision:** `agent.toml` holds the model ID (`claude-opus-5-5`), effort, token and turn limits,
  and a kill switch for each mode. The runner refuses to start a mode that is switched off and
  points to the manual fallback (`regtrust diff --verbose`). The core reads the model from config,
  never from its own code. The API's automatic refusal fallback, which retries a declined
  request on a different model, is not used: a refusal stops the run.
- **Paragraphs:** `mas-airm:5.3` contingency plans and tested kill-switch activation. `5.23(b)`
  kill switches or override mechanisms. `5.25(a)` significant changes trigger review.
  `5.11(d)` managing changes to third-party AI. `1.10(d)` third-party AI risks. Implements
  `G-016` and `G-020`.
- **How it is satisfied:** A test switches full review off and checks the runner refuses to
  start. Changing `agent.toml` is a gated change under `G-006`. Leaving the fallback off means
  every finding in a run comes from the pinned model, so a benchmark result describes the model
  that will be used.

### G-037 · The watchlist is curated by a named person and changed only by reviewed PR

- **Date:** 2026-12-09 · **Status:** proposed · **Design doc:** [regulation watch](../design/regulation-watch.md)
- **Decision:** `watchlist.toml` lists every page and feed the watcher checks, with the regulator,
  jurisdiction, the documents it can announce, the check frequency, an owner and a reason. It is
  changed only by pull request. Trang owns it until a bank reassigns the role.
- **Paragraphs:** `mas-airm:5.4(g)` documentation of "data sourcing" and "recording approvals ...
  related to data". `4.7` inventory attributes including data used, dependencies and owners.
  `5.25(b)` change control with version control.
- **How it is satisfied:** The watchlist is the list of data sources for regulation text (5.4(g)),
  and each target names its owner (4.7). Git history records who added each target, when and why
  (5.25(b)).

### G-038 · The watcher only raises change events; a person triages each event

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** A detected change produces a `change_event`. A person labels each event (new
  version, consultation, noise, irrelevant) before anything is registered. Events labelled noise
  are counted, not deleted. Extends `G-007`: detection is automatic, registration is not.
- **Paragraphs:** `mas-airm:5.25(c)` "clear definitions of what can be updated automatically".
  `5.9(c)` designing systems to enable human oversight. `5.4(c)` data accuracy and recency.
- **How it is satisfied:** The watcher's automatic scope is "notice and tell a person", which is
  added to the table in section 3 of the change-mode design. A wrong "irrelevant" would hide a new
  rule from every later step, so that judgement stays with a person (5.9(c)).

### G-039 · Acquisition ladder; never get around bot protection

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** Files are acquired by an official feed or API where one exists, then by direct
  download from the registered URL, then by a manual request that a person fulfils. Every
  automatic request uses an honest User-Agent, obeys robots.txt, stays under one request per host
  every 10 seconds and one check per target per day, and uses conditional requests. A refusal
  (403, 429, challenge page, HTML instead of PDF) stops automatic attempts for that host until the
  next scheduled check and opens a manual request. No browser impersonation, headless browsers for
  passing challenges, proxy rotation or CAPTCHA solving.
- **Paragraphs:** `mas-airm:5.4(g)` documentation of data sourcing. `5.4(c)` data recency.
  `1.10(d)` risks from third parties the system depends on.
- **Other sources:** MAS website terms of use (no unreasonable load on MAS systems; downloading
  for personal, non-commercial use). FEAT Ethics: the system should be one a regulator would
  consider fair dealing with its own website.
- **How it is satisfied:** The route used is recorded on each acquisition (5.4(g)). The manual
  rung means a blocked site delays a version but never leaves it missing (5.4(c)). Treating the
  regulator's site as a dependency it does not control, and not working around its controls, is
  how the 1.10(d) risk is handled.

### G-040 · Raw files stored by content hash; every version traces to its acquisition

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** Raw files are stored under their SHA-256. Each `versions` row points to its file
  hash and to an `acquisitions` row (route, source URL, acquired by, time, checks passed, and the
  fetch attempt, manual request or change event behind it). Existing files are migrated as route
  `legacy`.
- **Paragraphs:** `mas-airm:5.4(g)` data lineage. `5.17` documentation detailed enough to
  "understand and potentially replicate". `5.25(b)` traceability and rollback. `5.5` transparency
  so users can assess reliability.
- **How it is satisfied:** A finding's citation (`G-008`) resolves to a paragraph, its version,
  the exact bytes it was parsed from and how those bytes were obtained, in one query (5.4(g),
  5.17). A reviewer can see that a finding rests on a human-supplied file and weigh it (5.5).
  Content addressing means re-runs never duplicate data and old bytes are never overwritten
  (5.25(b)).

### G-041 · Files supplied by a person pass extra checks and are logged as human-acquired

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** A file from `regtrust import` or the inbox must pass: PDF magic bytes; a hash not
  already stored under another version; the page-1 title matches the registered document; the
  printed date matches the version label; the existing blocking quality checks. The person
  confirms the URL they downloaded it from. Failing any check blocks ingestion.
- **Paragraphs:** `mas-airm:1.10(a)` data poisoning. `5.4(c)` data accuracy. `5.4(g)` data
  sourcing and approvals. `5.22(b)` testing against manipulation and poisoning.
- **How it is satisfied:** The manual route is the easiest way for a wrong or altered file to
  enter the store, so it gets checks an automatic download does not need (1.10(a), 5.4(c)). The
  person's name and source URL are the approval record (5.4(g)). The benchmark gets a case with a
  mislabelled file to show the checks work (5.22(b)).

### G-042 · Source freshness is monitored with tiered thresholds

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** Per target, track the last successful check, blocked attempts, open manual
  requests and the share of events triaged as noise. Early warning when a target has not been
  checked successfully in twice its interval, or a manual request is open for 7 days; action level
  at four times the interval. An action-level breach is logged as an incident.
- **Paragraphs:** `mas-airm:5.23(a)` metrics with tiered thresholds. `5.23(b)` incident
  management. `5.24` re-validation triggered by monitoring breaches. `5.4(c)` data recency.
- **How it is satisfied:** A watcher that silently stops is the failure that matters most: no
  error appears, and a new rule is simply never seen. Freshness metrics turn that silence into an
  alert (5.23(a)) and an incident (5.23(b)).

### G-043 · Regulator adapters are plain code, tested before use; a new jurisdiction is a change of scope

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** Each regulator's extraction and parsing rules live in an adapter behind one
  interface. Adapters are deterministic code with golden-file tests (synthetic fixtures, not
  copies of regulator documents) that block CI. Using Layer 1 against a new regulator requires an
  updated inventory entry and a GapBench case for that regulator before use.
- **Paragraphs:** `mas-airm:1.3` and footnote 6 exclude rule-based tools from the definition of
  AI. `5.14` testing before deployment. `5.25(a)` and footnote 49 list "scope of use" as a
  significant change. `4.7` approved scope of use in the inventory.
- **How it is satisfied:** Adapters add no AI surface (1.3). Golden tests are their pre-use
  testing (5.14). The approved scope is "MAS and HKMA"; widening it is treated as a significant
  change, not a data update (5.25(a), 4.7).

### G-044 · A bank profile sets jurisdiction scope; a coverage check flags gaps

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** A profile per (fictional) bank lists its entities, jurisdictions, licences and
  topics. A plain-code check reports every (jurisdiction, topic) pair with no source in
  `sources.toml` or no watch target. Layer 1 runs for an entity use only documents matching it.
- **Paragraphs:** `mas-airm:5.4(c)` data completeness. `4.7` approved scope of use. `5.5`
  transparency about limitations.
- **How it is satisfied:** The coverage report states exactly which obligations RegTrust is not
  watching for a given bank (5.4(c), 5.5), and scoping by entity keeps each run inside its approved
  scope (4.7).

### G-045 · Store facts, not pages; regulator documents stay local

- **Date:** 2026-12-09 · **Status:** proposed
- **Decision:** The watcher keeps only extracted facts from each page (title, "last revised" line,
  document links and their text) and their hash, not page copies. Regulator documents stay in
  `data/` on the user's machine, are never committed, and are never redistributed. The repository
  holds links, metadata and hashes only.
- **Paragraphs:** `mas-airm:5.4(g)` documentation of data sourcing. `5.4(d)` data classification.
- **Other sources:** MAS website terms of use prohibit caching and reproduction without prior
  written permission, and allow personal, non-commercial use of one downloaded copy.
- **How it is satisfied:** Third-party content is classified as "licensed for personal use" and
  handled accordingly (5.4(d)). Facts plus hashes are enough to detect and describe a change, so
  nothing more is kept. A bank adopting RegTrust would need its own arrangement with each
  regulator; this is open question 2 in the design doc.

### G-046 · Dagster orchestrates the watcher, locally and as an optional extra

- **Date:** 2026-12-09 · **Status:** decided by Trang on 2026-12-09 (decision card in the project
  thread, option "Dagster, local, optional"), over Prefect and plain cron.
- **Decision:** The watcher, acquisition and ingestion steps are plain Python functions with a CLI.
  A Dagster project, installed as an optional extra, wraps them: each table in the design's data
  model is an asset, each quality check is an asset check, the inbox is a sensor, and checks run on
  schedules. It runs on Trang's own machine, not in the cloud. CI and the tests never need
  Dagster.
- **Paragraphs:** `mas-airm:5.4(g)` data lineage. `5.23(a)` monitoring with key metrics and
  thresholds. `5.3` alternative or manual processes if a system fails.
- **How it is satisfied:** The asset graph records what each table is built from, and the UI shows
  that lineage (5.4(g)). Asset checks and run history are where the freshness metrics of `G-042`
  are recorded (5.23(a)). If Dagster fails or is removed, the same steps still run from the CLI or
  cron (5.3).

### G-047 · The UK FCA is the first regulator added after MAS and HKMA

- **Date:** 2026-12-09 · **Status:** decided by Trang on 2026-12-09 (decision card in the project
  thread, option "UK FCA"), over APRA and the EBA.
- **Decision:** The first new adapter is for the FCA Handbook. Its rules are structured HTML with
  coded provisions (for example `SYSC 6.1.1R`, R for rule and G for guidance), so the adapter must
  produce the same `Paragraph` records from HTML that the MAS and HKMA adapters produce from PDF.
  The FCA news feed is the first watch target for it.
- **Paragraphs:** `mas-airm:5.25(a)` and footnote 49 ("scope of use" as a significant change).
  `4.7` approved scope of use. `5.14` testing before deployment.
- **How it is satisfied:** Under `G-043`, Layer 1 is not run against FCA rules until the inventory
  entry adds the UK to its approved scope (4.7, 5.25(a)) and a GapBench case for a fictional UK
  entity passes (5.14). The adapter itself is plain code with golden-file tests.

### G-048 · Insurance is in scope: MAS Notice 314 and a fictional life insurer, Kestrel Bay Life

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (context update in the project
  thread, plan item B). **Built:** 2026-12-19, case `kb-aml-life-full`; answer key reviewed
  and confirmed by Trang on 2026-12-19; outside review pending (G-019).
- **Decision:** Add MAS Notice 314 (AML/CFT for life insurers) as a regulation source, a fictional
  life insurer "Kestrel Bay Life" with its own AML/CFT policy and obligations register, and a
  GapBench full-review case with planted gaps. Claude builds the plumbing; Trang reviews the planted
  gaps and the answer key before the case counts.
- **Paragraphs:** `mas-airm:4.7` approved scope of use. `5.25(a)` and footnote 49: a change of
  scope of use is a significant change. `5.14` testing before deployment. `5.4(c)` data accuracy,
  completeness and recency.
- **How it is satisfied:** Layer 1's approved scope widens from "banks, MAS and HKMA" to "banks and
  life insurers, MAS and HKMA". The inventory rows of `G-001` are updated before the first run on
  an insurer policy (4.7), and no Layer 1 result on insurer policies is relied on until the new
  GapBench case passes (5.14, 5.25(a)). Notice 314 is registered under `G-007` like any version.

### G-049 · Control assessment is a third use case of Layer 1, with its own inventory row and materiality assessment

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (in scope, plan item D);
  inventory and materiality proposed. **Built:** not yet; starts after the agent passes one
  full-review case and the insurer case exists.
- **Decision:** Layer 1 extends from regulation → policy to regulation → policy → control →
  evidence. "Control assessment" is a third use case of the same system, next to policy gap
  review and regulatory change impact review, with its own inventory row and its own risk
  materiality assessment.
- **Paragraphs:** `mas-airm:1.4(c)` a use case is "a specific real-world context". `4.5` inventory
  of use cases. `4.7` attributes including purpose, scope, data and owners. `4.10` to `4.13`
  materiality assessed per use case on impact, complexity and reliance.
- **How it is satisfied:** Control assessment has different inputs (a control library, evidence
  logs), different outputs (control findings) and a different failure mode (calling a weak control
  effective), so it is a different context under 1.4(c). Its materiality is likely higher than
  policy review on impact (4.12(a)): a wrong "effective" verdict can hide a control failure that
  exists in practice, not only on paper. The assessment is written before the first run.

### G-050 · Test of design by the agent; test of operating effectiveness by plain code with a logged random seed

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (plan item D).
- **Decision:** The **test of design** (does the control's procedure, frequency, scope and
  threshold meet the obligation?) needs reading comprehension, so the agent does it and quotes
  both the obligation and the control. The **test of operating effectiveness** (did the control
  run as designed?) is plain code: it samples the evidence log, counts exceptions against the
  control's rule, and records the sample size and random seed so the test can be re-run exactly.
  The agent may explain an operating result in words but never changes it.
- **Paragraphs:** `mas-airm:1.3` and footnote 6: rule-based tools are not AI. `5.12` and `5.13`
  justify more complex systems over simpler alternatives and weigh hallucination risk. `5.14(c)`
  favours simpler models. `5.5` and `5.6` explainability.
- **How it is satisfied:** This applies `G-005` to controls. Counting exceptions in a sample is a
  rule, so an AI would add risk and no benefit (5.12, 5.13). A logged seed and sample make every
  operating result reproducible by a reviewer or by Layer 2 (5.5, 5.6).

### G-051 · Four finding types; control findings use the shared output format

- **Date:** 2026-12-15 · **Status:** proposed
- **Decision:** Control assessment reports four finding types: **policy gap** (the policy does
  not cover the obligation), **missing control** (no control implements it), **design
  deficiency** (a control exists but would not meet the obligation even if run perfectly), and
  **operating deficiency** (a well-designed control did not run as designed). Control findings use
  the shared run file of `G-027`: stable IDs, version-pinned citations to the regulation, policy
  and control, a step reference, and review state `pending`. New tools, all draft-only or
  read-only: `read_control`, `run_control_test` (plain code), `record_control_finding`.
- **Paragraphs:** `mas-airm:5.5` and `5.6` explainability. `5.9` human oversight. `5.17`
  documentation for reproducibility. `5.23(a)` monitoring.
- **How it is satisfied:** Separate types tell the reader what kind of fix is needed (write
  policy, build a control, redesign it, or enforce it), which is the explanation 5.6 asks for. The
  shared format means the harness, the review queue, the dashboard and Layer 2 need no new
  interface.

### G-052 · Fictional controls and evidence logs with planted failures; the generator is plain code and seeded

- **Date:** 2026-12-15 · **Status:** proposed
- **Decision:** A fictional control library (about 15 to 20 controls for Kestrel Bay Life, each
  with ID, objective, linked obligation and policy clause, owner, type, frequency and procedure) is
  written by Trang. Fictional evidence logs (transaction alerts, suspicious transaction report log,
  customer due diligence records) come from a seeded generator, which Claude may build; Trang
  chooses the planted failures. The answer key for GapBench case `kb-ctrl-aml-life` is
  harness-only, as in `G-033`.
- **Paragraphs:** `mas-airm:5.4(d)` data classification. `1.11` no real customer data needed.
  `5.14(b)` testing with planted cases and error analysis. `5.17` reproducibility.
- **How it is satisfied:** No real bank, insurer or customer data is used (5.4(d), `G-015`). A
  fixed seed reproduces the same evidence logs, so a score can be re-checked (5.17). Planted
  failures cover each of the four finding types so results can be broken down by type (5.14(b)).

### G-053 · Plain-English change summaries are drafted by the agent and approved by a person before the digest

- **Date:** 2026-12-15 · **Status:** proposed. **Built:** not yet (plan item C).
- **Decision:** For each change triaged as substantive in change mode, the agent drafts a short
  summary: what changed, who it affects, and the effective date, quoting the changed words. A
  person approves or edits each summary; only approved summaries go into a weekly digest compiled
  by plain code. Trang writes the summarising prompt. The minimal regulation watch for this covers
  MAS pages only, without Dagster.
- **Paragraphs:** `mas-airm:4.7` purpose and scope recorded in the inventory. `5.5` and `5.6`
  explainability. `5.9` and `5.9(c)` human oversight and approval. `5.14` testing before use.
- **How it is satisfied:** Summarising is a new AI output inside the change-mode use case, so its
  inventory row is updated (4.7). The quote requirement lets code check each summary against the
  regulation text, the same check as severity quotes in `G-011`. Human approval keeps a wrong
  summary out of the digest (5.9(c)). A summary check is added to the change-mode GapBench cases
  before the digest is used (5.14).

### G-054 · Dashboards and reports show approved findings only, with a trust strip

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (approved findings only, a
  lean Board view plus an analyst view); trust strip proposed. **Built:** 2026-12-19, first version: review log (G-062),
  reporting data layer, Streamlit Board and analyst views, CSV export. Change funnel, burn-down,
  remediation timeline and control 2x2 wait for the data they need.
- **Decision:** Every chart, report pack and executive summary is built only from findings a
  person has approved. Two views: a Board view (two or three charts, a headline sentence) and a
  management and analyst view (heatmap, change funnel, remediation timeline, burn-down, control
  2x2, treemap, agent trust). Every view carries a trust strip: share of findings human-approved,
  latest GapBench score, and data freshness. Planned in Streamlit; the same data model could feed
  Power BI.
- **Paragraphs:** `mas-airm:2.5(b)` and footnote 13: human oversight of AI outputs. `5.9` human
  oversight and automation bias. `5.5` explainability. `5.23(a)` monitoring with key metrics.
- **How it is satisfied:** A draft never reaches a Board view, so senior readers never see an
  unreviewed AI output as fact (2.5(b), `G-013`). The trust strip shows the reader how far to rely
  on the numbers (5.5), and the agent trust chart reuses the monitoring metrics of `G-018` (5.23(a)).

### G-055 · Dagster, the UK FCA, multi-agent work and HKMA expansion are parked

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (context update, "Parked").
- **Decision:** `G-046` (Dagster) and `G-047` (UK FCA) stay decided but are not built for now.
  Multi-agent work and new HKMA sources are also parked. New work follows the order A (agent core)
  → B and E plumbing in parallel → C → D → F (demo, README, blueprint).
- **Paragraphs:** `mas-airm:4.7` approved scope of use. `5.25(a)` and footnote 49: scope changes
  need review.
- **How it is satisfied:** The approved scope of use does not widen to the UK until `G-047` is
  resumed with its own GapBench case. Parking is recorded so the design docs are not read as
  current plans.

### G-056 · Scope is the Singapore market only; other markets are future work on the same core

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (project thread).
- **Decision:** The approved scope of use is Singapore: MAS regulations are audited, and the
  system governs itself under the MAS Guidelines on AI Risk Management and the FEAT principles.
  The HKMA source and the `kb-aml-hk-full` case stay in the repository and its tests but are not
  extended or relied on. Other markets and risk categories are future directions (README). A new
  market is added to the same core through a regulator adapter, jurisdiction as data in the bank
  profile, and a common control framework that maps each requirement to MAS and to the local
  source, never as a separate pipeline. This narrows `G-048` to MAS Notice 314 and keeps
  `G-047` (UK FCA) parked under `G-055`.
- **Paragraphs:** `mas-airm:4.7` approved scope of use. `5.25(a)` and footnote 49: a change of
  scope of use is a significant change. `5.14` testing before deployment.
- **How it is satisfied:** The inventory records Singapore as the approved scope (4.7). Any later
  market needs an inventory update and its own GapBench case before use (5.14, 5.25(a)), as in
  `G-043`.

### G-057 · Claude writes the agent core; Trang reviews it and must be able to explain every line

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (project thread).
- **Decision:** The agent core (`core.py`, `prompts.py`, `guardrails.py`) is written by Claude,
  reversing the split in `G-033`, where Trang was to write it. Trang reviews the pull request and
  owns the core from merge: every later change to it goes through Trang. The code is kept small
  and commented for a reader who knows loops and functions, so the owner can explain each design
  choice. The rest of `G-033` (no answer key in the workspace, the core never imports it) still
  holds.
- **Paragraphs:** `mas-airm:5.17` documentation detailed enough "to understand and potentially
  replicate". `5.18` and `5.20` reviews by parties not involved in development. `5.17(f)` key
  assumptions, limitations and mitigants.
- **How it is satisfied:** Only partly. `G-033` noted that splitting the work was "a small step
  towards the independence `G-019` records as missing". With one author for plumbing and core,
  that step is lost: the code that scores and logs the agent was written by the same party as the
  code being scored. Mitigations: the GapBench answer keys and pass marks are unchanged by this
  work; the harness's plain-code checks run on the finished run, not on the core's word; and the
  outside reviewer of `G-019` reviews the core along with the benchmark results. The owner reviews
  every line before merge (5.17).

### G-058 · Model calls go through one provider function; Gemini free tier first, Claude kept as an option

- **Date:** 2026-12-15 · **Status:** decided by Trang on 2026-12-15 (provider choice); proposed
  (the exact model pin).
- **Decision:** Every model call goes through `llm.call_model`, which translates a neutral
  conversation format to the provider named in `agent.toml`. Two providers are supported: Gemini
  (google-genai SDK) and Claude (anthropic SDK). The first provider is the Gemini API free tier,
  because there is no paid API budget yet. The model pin first chosen, `gemini-2.5-flash`, was
  replaced the same day by `gemini-3.5-flash-lite` (`G-061`). Claude (`claude-opus-5-5`) stays
  supported and is one config change away. API keys come from environment variables only
  (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`), optionally loaded from a local `.env` file that is in
  `.gitignore`; `.env.example` shows the names with no values.
  **Free-tier data use:** Google's pricing page says free-tier content is used to improve its
  products, and paid-tier content is not. This is accepted only because everything the agent
  sends is fictional (the GapBench policies, registers and bank) or public regulation text. The
  free tier must never be used with real bank data or any confidential document.
- **Paragraphs:** `mas-airm:1.10(d)` third-party AI risks. `5.10` testing third-party AI in the
  context of the use case. `5.11(d)` managing changes to third-party AI. `5.25(a)` a change of
  model is a significant change. `5.4(d)` data classification: only data classed as public or
  fictional may go to a provider that may train on it.
- **How it is satisfied:** Provider and model are pinned in `agent.toml` and recorded in every run
  file; the version the API reports is logged on every step (`G-020`, `G-036`). Switching provider
  or model needs a full GapBench re-run before use (5.25(a)); scores from one model say nothing
  about another (5.10). The SDKs' own retries handle the free tier's rate limits; there is still no
  automatic fallback to a different model. Gemini thinking runs at the model's default level; the
  `effort` setting applies to Claude only. **Limitation:** free-tier rate limits and model
  availability can change without notice; a run that fails on limits is visible as a crash, never
  silently degraded.

### G-059 · Core guardrails: no citation without reading, read budget, untrusted-text wrapping, stop rules, pending check

- **Date:** 2026-12-15 · **Status:** proposed
- **Decision:** `guardrails.py` adds five plain-code checks on top of what the tools already
  enforce (`G-034`): (1) `record_finding` is refused if it cites a regulation paragraph or policy
  clause the agent has not read in full in this run (a search snippet does not count); (2) after
  25 reads in a row without recording anything, further reads are refused until something is
  recorded; (3) every read tool result is wrapped in `<document_text trust="untrusted">` with a
  note that instructions inside are not to be followed; (4) the loop stops at the `agent.toml` turn
  limit or after six failed tool calls in a row, and logs why; (5) after the loop, any finding not
  `pending` is an error. A refused call is logged as a refusal and the reason is sent back to the
  model so it can correct itself.
- **Paragraphs:** `mas-airm:1.10(a)` prompt injection. `5.22(b)` testing against manipulation.
  `5.15` testing "the effectiveness of associated guardrails". `5.9` and `2.5(b)` human oversight:
  every finding goes to a person. `5.17` reproducibility: a stopped run says why.
- **How it is satisfied:** Each guardrail has a test in `tests/test_agent_guardrails.py` that shows
  it blocking (5.15). Wrapping is a mitigation, not a guarantee: the GapBench `injection_resisted`
  hard rule is the test of whether it works with a real model (5.22(b), `G-028`).

### G-060 · The loop, not the model, decides when a full review is finished

- **Date:** 2026-12-15 · **Status:** proposed
- **Decision:** When the model says it is done, `core.py` reads the register through the logged
  tool and checks every requirement has a finding. If some do not, it tells the model which ones,
  at most twice, then stops. Any stop reason other than "wants tools" or "done" (reply cut off,
  refusal, anything unexpected) stops the run with the reason in the step log, rather than
  guessing how to continue. One conversation covers the whole register; one conversation per
  requirement is a later option to measure on GapBench (guide, design question 1).
- **Paragraphs:** `mas-airm:5.14` testing before use: completeness is a pass mark (1.00).
  `5.23(a)` monitoring actions taken. `5.23(d)` logging prompts and responses: the completeness
  reminder is itself a logged message.
- **How it is satisfied:** Tests with a scripted model check the reminder lists the missing
  requirements, is limited to two, and that every other stop reason ends the run with a logged
  reason.

### G-061 · Model pin changed to `gemini-3.5-flash-lite`: `gemini-2.5-flash` is closed to new users

- **Date:** 2026-12-15 · **Status:** proposed
- **Decision:** `agent.toml` pins `gemini-3.5-flash-lite` instead of `gemini-2.5-flash`. Trang's
  first live call returned HTTP 404: `gemini-2.5-flash` "is no longer available to new users",
  naming `gemini-3.5-flash-lite` as the replacement. Google's documentation agrees: the
  deprecations page limits 2.5 access to earlier users and recommends 3.5 Flash-Lite or 3.8
  Flash for new projects, and the model page lists `gemini-3.5-flash-lite` as stable, with
  function calling and thinking. It is pinned by its stable ID, not a `-latest` alias, so the
  served model cannot change under us. No run had been scored on the old pin, so no result is
  lost. `gemini-3.8-flash` is the stronger alternative if it is free on the owner's key; moving
  to it is another change under this entry's rules.
- **Paragraphs:** `mas-airm:5.11(d)` managing changes to third-party AI: here the provider
  withdrew the model. `5.25(a)` a model change is a significant change. `1.10(d)` third-party AI
  risks. `5.10` testing third-party AI in context.
- **How it is satisfied:** The change was found by a live call failing loudly, not by a silent
  substitution: there is no automatic fallback (`G-036`). The first GapBench run on the new pin
  is its test before use (5.10, 5.25(a)). **Limitation:** a Flash-Lite model may reason less well
  than a full Flash or Pro model; GapBench will show whether it meets the pass marks.

### G-062 · Review decisions are an append-only log with a named person; reports read only the latest approved or edited decision

- **Date:** 2026-12-19 · **Status:** proposed
- **Decision:** A person records a decision on each finding with `regtrust review decide`:
  approved, edited (with a corrected status or reason) or rejected (with a note saying why). The
  decision names the person; names that stand for software ("agent", "Claude", "code" and
  similar) are refused. Decisions are appended to a `reviews` table in a local DuckDB file and
  never updated or deleted; the latest decision for a finding is the one in force. The review
  queue (`regtrust review queue`) lists every finding, undecided first, then by tier, and filters
  nothing. Reports, the CSV export and the dashboard use only findings whose latest decision is
  approved or edited; pending and rejected findings are counted on the trust strip but never shown
  as results. The dashboard's demo mode uses GapBench's reference run with simulated decisions and
  says so in a banner on every page.
- **Paragraphs:** `mas-airm:5.9` and `5.9(c)` human oversight and approval. `2.5(b)` and footnote
  13 human oversight of AI outputs. `5.17` documentation for reproducibility. `5.23(a)` monitoring.
- **How it is satisfied:** This is the mechanism behind `G-013` and `G-054`: nothing the agent
  writes reaches a reader until a named person approves it (5.9(c)). The append-only history shows
  who decided what and when, including decisions later reversed (5.17). The share of decisions
  that edit or reject a finding is the reviewer overturn rate of `G-018`, shown on every view
  (5.23(a)).

### G-063 · The regulatory change track: each changed paragraph moves through named stages, by named people, with checking scaled to its tier

- **Date:** 2026-12-19 · **Status:** proposed. **Built:** first version (plan item C, change
  track only; the audit issue track comes later).
- **Decision:** `regtrust change scan` puts every changed paragraph found by the diff on a change
  list. A person then moves each item through six stages, taken from regulatory change practice
  (ServiceNow's regulatory change workflow, Wolters Kluwer) and recorded in the plan C design doc:
  spotted, triaged (does it apply?), impact assessed, plan approved, implemented, closed. Each
  move names the person, is appended to a `change_moves` table and is never updated or deleted;
  an item's state is replayed from its moves. Rules in code:
  - a change that does not apply closes only with a reason, and stays on the list;
  - the impact assessment records severity and coverage, and the tier follows from the existing
    GapBench rule (Tier 1: S4 or S3 gap; Tier 2: other gap; Tier 3: no gap);
  - Tier 3 closes after assessment with a reason; Tier 1 and 2 need an approved plan with a named
    owner and due date (IIA Global Internal Audit Standard 15.1), and evidence when implemented;
  - a Tier 1 item must be closed by a second person, not the person who implemented it;
  - a plan or evidence can be sent back one stage, with a reason;
  - a due date can move only with an explanation, and every revision is counted (IIA Standard
    15.2: an explanation for actions that miss their dates);
  - an item can be escalated to senior management, the Risk Committee or the Audit Committee
    (MAS Guidelines on Risk Management Practices: Internal Controls 2.6.8, 2.7.1 and 2.7.4).
  `regtrust change digest` prints the weekly digest: open items by stage, average days to close,
  average days added by revisions, then new, moved, sent back, overdue, escalated and closed
  items, one line each. Who may record each kind of move (`WHO_MAY`) is left empty for Trang to
  decide. The one-line "what changed" summary is written by a person for now; the agent-drafted
  summary of `G-053` plugs in later, with the same approval.
- **Paragraphs:** `mas-airm:5.9` and `5.9(c)` human oversight and approval. `2.5(b)` and footnote
  13 human oversight of AI outputs. `5.17` documentation for reproducibility. `5.23(a)` monitoring.
- **How it is satisfied:** No AI moves an item: every move names a person, and software names are
  refused, as in `G-062` (5.9, 5.9(c)). The diff that starts each item is plain code. The
  append-only moves are the audit trail of who decided what and when, including plans and evidence
  sent back (5.17). The digest's overdue, revision and escalation counts are the monitoring view
  (5.23(a)). **Limitation:** Tier 2 closures are not yet sampled for re-checking; the plan C design
  recommends a quarterly sample.
