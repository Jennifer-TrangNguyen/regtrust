# Regulation watch and multi-country ingestion

Status: **Proposed, Phase 1 (design before code).** Waiting for review and sign-off by the
system owner. Nothing in this document is implemented yet.

This extends component 1, the regulation pipeline, from "download the versions listed in
`sources.toml`" to "notice when a regulator publishes something new, get the file by a route that
respects the regulator's site, and prove where every paragraph came from". It also opens the
pipeline to regulators outside Singapore and Hong Kong.

Every decision links to an entry in the [governance log](../governance/governance-log.md)
(`G-037` to `G-045`). Paragraph references use the pipeline's IDs, pinned to
`mas-airm@2026-10-07`.

> **Citation note.** The `mas-airm` PDF could not be opened from the cloud machine this design was
> written on (MAS's site refuses the connection). Every paragraph cited below is one already
> cited, and checked against the PDF, in an earlier governance entry. No new paragraph is cited
> from memory.

## 1. What this adds, and what it does not

| Today | After this design |
| --- | --- |
| A person reads regulator websites and edits `sources.toml` when they notice a new version | A watcher checks a human-curated **watchlist** on a schedule and raises a **change event** when something new appears |
| `regtrust fetch` tries one URL; if blocked, the README tells you to download it by hand | An **acquisition ladder**: official feed or API, then a direct download, then a **manual request** that a person fulfils by dropping the file in an inbox folder |
| Raw files are stored as `data/raw/<doc>/<version>.pdf` | Raw files are **content-addressed** (stored by their SHA-256), so the same file is never stored twice and every version points to the exact bytes it came from |
| `versions` records URL and hash | Every version records **how it was acquired**: by which route, by whom, when, from which change event. A finding's citation traces back to that record (**lineage**) |
| MAS and HKMA parsing rules live inside `parse.py` (`margin_notes = true`) | Each regulator gets an **adapter** behind one interface. Adding the UK's FCA or Australia's APRA means writing one adapter and its tests |
| Scope is SG and HK | A **bank profile** lists the jurisdictions and licence types a bank operates under; a coverage check flags any applicable topic with no watched source |

**Not in scope:**

- Getting around bot protection in any form: no fake browser headers, no headless browser to
  pass a challenge page, no rotating or residential proxies, no CAPTCHA solving (`G-039`).
- Automatic registration of a new version. The watcher alerts; a person still registers the
  version and its effective dates (`G-007`, `G-038`).
- Any AI in the watcher. Detection, extraction, hashing and diffing are plain code (`G-005`,
  `G-043`).

## 2. The workflow, step by step

This replaces step 0 ("Detect") of [change mode](layer1-change-mode.md#2-the-workflow-step-by-step)
with steps W1 to W6. Step 1 onward of change mode is unchanged.

| # | Step | Done by | Output | Log |
| --- | --- | --- | --- | --- |
| W0 | **Curate** the watchlist: which pages and feeds, for which documents, how often | Human (watchlist owner) | `watchlist.toml`, reviewed in a PR | `G-037` |
| W1 | **Check** each due target: feed first, then the page | Code, on a schedule | A `fetch_attempt` row: route, HTTP status, outcome, content hash | `G-039`, `G-042` |
| W2 | **Detect**: compare the extracted facts with the last snapshot | Code | A `change_event` when they differ ("new PDF link on the Notice 626 page") | `G-038` |
| W3 | **Triage the event**: real new version, consultation, noise, or irrelevant | Human | Event status; noise is counted, not hidden | `G-038` |
| W4 | **Register** the version (existing step 1) | Human | `[[document.version]]` with issue and effective dates | `G-007` |
| W5 | **Acquire** the file: feed/API, then direct download, then manual request | Code, then human if needed | A raw artifact stored by hash, with its acquisition record | `G-039`, `G-040`, `G-041` |
| W6 | **Ingest, check, diff** (existing pipeline, via the regulator's adapter) | Code | Paragraphs, quality issues, `ParagraphChange` list; hands off to change mode | `G-040`, `G-043` |

Why W3 is a human step: a page change might be a consultation paper, a typo fix in a FAQ, or a
new version of the notice. Telling these apart reliably needs reading, and a wrong
"irrelevant" here hides a new rule from everything downstream, the same risk as triage step 3b in
change mode. The volume is low (a handful of events a month across all sources), so a person can
do it. If volume grows, an AI pre-sort could be proposed later as its own use case, with its own
risk assessment.

## 3. The watchlist

A human-curated TOML file, next to `sources.toml`. Adding, removing or changing a target is a PR,
so every change has an author, a reviewer and a date (`G-037`).

```toml
[[target]]
id = "mas-notice-626-page"
regulator = "MAS"
jurisdiction = "SG"
kind = "page"                       # page | feed | api
url = "https://www.mas.gov.sg/regulation/notices/notice-626"
watches = ["mas-n626"]              # documents in sources.toml this target can announce
check_every = "7d"                  # regulators publish rarely; daily is the fastest allowed
owner = "Trang"
why = "AML/CFT notice for banks; applies to Kestrel Bay Bank SG branch"

[[target]]
id = "hkma-guidelines-feed"
regulator = "HKMA"
jurisdiction = "HK"
kind = "feed"
url = "https://www.hkma.gov.hk/eng/other-information/rss/rss_guidelines.xml"
watches = ["hkma-amlcft-ai"]
match = ["anti-money laundering", "AML", "counter-financing"]   # feed items worth an event
check_every = "1d"
owner = "Trang"
why = "HKMA's official guidelines feed; preferred over scraping the page"
```

**What the watcher stores: facts, not pages (`G-045`).** It does not keep copies of web pages.
From each page it extracts, through the regulator's adapter, a small set of facts: the page
title, the "last revised" line if there is one, and the list of document links with their link
text. It stores those facts and their hash. A change event is a change in the facts: a new PDF
link, a changed "last revised" date, a link that disappeared. This has three benefits:

1. **No noise from menus, banners or "page last updated" footers.** Only the extracted facts are
   compared, so a redesigned navigation bar is not an update.
2. **The event says what changed** in one line ("new link: *MAS Notice 626 (Amendment) 2026*"),
   which makes W3 fast.
3. **It respects the regulator's terms.** MAS's terms of use prohibit caching its pages and
   reproducing content without permission. Storing a list of link titles and a hash is far
   closer to "noting that a page changed" than to caching it.

For feeds, each item's GUID, title, link and date are the facts.

## 4. The acquisition ladder

A **route** is a way of getting a file. The ladder tries routes in order and records which one
worked (`G-039`).

| Rung | Route | When | Recorded as |
| --- | --- | --- | --- |
| 1 | **Official feed or API** | The regulator offers one for this document type | `feed` / `api` |
| 2 | **Direct download** from the URL registered in W4, from wherever the runner is | Always tried if allowed by robots.txt | `http-cloud` or `http-local` |
| 3 | **Manual request** | Rung 2 was refused, or robots.txt disallows it | `human`, with the person's name |

Rules that apply to every automatic request:

- **Honest identity.** The User-Agent says `RegTrust/<version> (open-source research project;
  <repo URL>)`. It is never changed to look like a browser.
- **robots.txt is checked** per host (cached for 24 hours). A disallowed path goes straight to
  rung 3.
- **Polite rate.** At most one request per host every 10 seconds, at most one check per target
  per day, conditional requests (`If-None-Match`, `If-Modified-Since`) wherever the server
  supports them, so an unchanged page costs the regulator almost nothing.
- **A refusal is an answer, not a puzzle.** A 403, a 429, a challenge page or HTML where a PDF
  was expected marks the attempt `blocked`. The watcher does not retry that host until the next
  scheduled check, and opens a manual request instead.

### Why regulator sites refuse automated downloads, and what that means here

Most regulator sites sit behind a bot-protection service. These services score each request,
and requests from cloud data centres (AWS, Google Cloud, GitHub Actions) score badly, because that
is where most scrapers and attack traffic come from. A request from a home or office connection,
at a human pace, usually passes. This is why the first pipeline run on a cloud machine was
refused by MAS and HKMA, and why this design was written without being able to open the MAS PDF.

The consequence for the design: **the scheduled watcher runs on Trang's own machine** (decision
in section 9), and the cloud CI only runs tests on synthetic files. When even that is refused,
rung 3 hands the job to a person, which is slower but always works.

### Rung 3: the manual request and the inbox

1. The watcher writes a `manual_request` row (document, version, URL, reason it could not fetch)
   and shows it in `regtrust watch status`. It can also send a desktop notification or email.
2. A person opens the link in a browser, downloads the file, and either runs
   `regtrust import <doc> <version> <file>` (exists today) or drops the file into
   `data/inbox/<request_id>/`.
3. The inbox check (`G-041`) runs the **same validation as an automatic download, plus two more
   checks**, because a file a person supplies is a way for wrong or tampered data to get in
   (`mas-airm:1.10(a)`, data poisoning):
   - It is a PDF (magic bytes), and not a file already stored under another version (hash).
   - The title on page 1 matches the registered document's title.
   - The date printed on the document ("last revised on ...") matches the version label.
   - It parses and passes the existing blocking quality checks.
   - The person confirms the URL they downloaded it from. The acquisition record stores their
     name, the time and that URL.
4. The request closes and W6 runs as if the file had been downloaded automatically.

A finding citing a paragraph from this file can be traced to "downloaded by Trang from
mas.gov.sg on 9 Dec 2026, request MR-0007, title and date checks passed".

## 5. Regulator adapters

An **adapter** holds everything that differs between regulators, behind one interface. The rest
of the pipeline (storage, quality checks, diff, change mode) never needs to know which regulator a
document came from.

```python
class RegulatorAdapter(Protocol):
    regulator: str          # "MAS"
    jurisdiction: str       # "SG"

    def extract_facts(self, html: str, url: str) -> PageFacts:
        """Title, 'last revised' line and document links from one page. No other content kept."""

    def feed_items(self, xml: bytes) -> list[FeedItem]:
        """Parse the regulator's feed, if it has one."""

    def parse(self, raw: RawArtifact, doc: SourceDocument) -> ParsedDocument:
        """Turn the raw file into numbered paragraphs with stable IDs."""

    def document_date(self, raw: RawArtifact) -> str | None:
        """The date printed on the document, used by the inbox check."""
```

| Regulator | Jurisdiction | Format | Feed | Notes |
| --- | --- | --- | --- | --- |
| MAS | SG | PDF | No public RSS found; email subscription only | Existing parser; struck-through text removal |
| HKMA | HK | PDF | Yes: guidelines, circulars, press releases | Existing parser with margin notes |
| FCA | UK | **HTML** (Handbook) | Yes: news feed | Rules are numbered provisions like `SYSC 6.1.1R`, not PDF paragraphs |
| APRA | AU | PDF | To be checked | Prudential standards, e.g. CPS 230 |
| EBA | EU | PDF | Yes | Guidelines with numbered paragraphs; titles and numbering differ per language version |

**Challenge: the FCA is the real test of the interface.** MAS and HKMA both publish PDFs with
numbered paragraphs, so an interface designed around them will quietly assume PDFs. The FCA
Handbook is structured HTML, where each provision has a code and a type letter (R for rule, G for
guidance). If the adapter can turn that into the same `Paragraph` records (`para_id =
"fca-sysc:6.1.1R"`), the interface is genuinely regulator-neutral. This is why section 9 suggests
the FCA as the first new regulator rather than one that also publishes PDFs.

Each adapter is plain code, not AI (`mas-airm:1.3`, footnote 6), and is tested before its sources
are used: a set of saved sample files with the expected paragraphs, the same approach as
`tests/test_real_world_cases.py` (`G-043`). The sample files are synthetic or generated
fixtures, never committed copies of regulator documents.

## 6. Bank profiles and jurisdiction scope

Which regulations apply depends on where the bank operates and what licences it holds. A bank
profile makes that explicit (`G-044`):

```toml
# profiles/kestrel-bay-bank.toml  (fictional bank)
bank = "Kestrel Bay Bank Ltd"
fictional = true

[[entity]]
name = "Singapore Branch"
jurisdiction = "SG"
licences = ["full-bank"]
topics = ["aml-cft", "ai-risk"]

[[entity]]
name = "Hong Kong Branch"
jurisdiction = "HK"
licences = ["authorized-institution"]
topics = ["aml-cft"]
```

Two plain-code checks use it:

1. **Coverage check:** every (jurisdiction, topic) pair in the profile must have at least one
   document in `sources.toml` and at least one watch target that announces it. A pair with none
   is reported as a **coverage gap** ("SG ai-risk: no watched source"). This is the data-quality
   check for *completeness* across countries.
2. **Scoping for Layer 1:** a full review or change-mode run for an entity only uses documents
   whose jurisdiction and topic match that entity.

**Challenge: adding a country is not only a data change.** Layer 1's approved scope of use
(`mas-airm:4.7`) is "MAS and HKMA". Pointing it at FCA rules means a new jurisdiction, new
document formats and new failure modes, which is a change of scope of use under
`mas-airm:5.25(a)`, footnote 49. So the first run against a new regulator needs the inventory
entry updated and a GapBench case for that regulator before use, like any other significant
change (`G-043`). The adapter is cheap; the governance step is what takes time.

A related point to keep in mind: RegTrust governs itself under MAS's AI guidelines because it is
built in Singapore. A bank using it for its UK branch might also need to consider UK expectations
on AI in financial services. That is out of scope for this design but belongs in the risk
assessment once a non-Asian jurisdiction is added.

## 7. Data model and lineage

New and changed tables in the existing DuckDB store. New tables are shown in full; existing
tables show only the new columns.

```
watch_targets      target_id PK, regulator, jurisdiction, kind, url, check_every,
                   owner, watches[]                          -- loaded from watchlist.toml
fetch_attempts     attempt_id PK, target_id, at, route, runner (cloud|local),
                   http_status, robots_allowed, outcome (unchanged|changed|blocked|error),
                   facts_hash, duration_ms
page_facts         target_id, facts_hash, facts (JSON), first_seen, last_seen
                   PK (target_id, facts_hash)                -- one row per distinct state
change_events      event_id PK, target_id, from_hash, to_hash, detected_at, summary,
                   status (new|version|consultation|noise|irrelevant),
                   decided_by, decided_at
manual_requests    request_id PK, doc_id, version, url, reason, opened_at,
                   status (open|fulfilled|cancelled), fulfilled_by, fulfilled_at
raw_artifacts      sha256 PK, bytes, media_type, stored_path, first_acquired_at
acquisitions       acquisition_id PK, sha256 -> raw_artifacts, doc_id, version,
                   route, source_url, acquired_by (code|person's name), acquired_at,
                   attempt_id?, request_id?, event_id?, checks_passed[]
versions  (+cols)  sha256 -> raw_artifacts, acquisition_id, issued, effective,
                   registered_by, registered_at              -- issued/effective close G-023
regulators         regulator PK, jurisdiction, adapter, home_url, feed_urls[]
bank_profiles      bank, entity, jurisdiction, licences[], topics[]
```

**Content addressing.** Raw files live at `data/raw/by-hash/<first 2 chars>/<sha256>.<ext>`.
Storing a file whose hash already exists is a no-op, so re-running, re-importing or a regulator
re-posting an identical file never duplicates anything (`G-040`). The existing
`data/raw/<doc>/<version>.pdf` layout is migrated by hashing each file and recording it as an
acquisition with route `legacy`.

**Lineage, end to end.** A finding cites `{para_id, version, text_hash}` (`G-008`). From there:

```
finding citation
  -> paragraphs (doc_id, version, number, text_hash)
    -> versions (sha256, acquisition_id, registered_by, effective)
      -> acquisitions (route, source_url, acquired_by, checks_passed)
        -> fetch_attempts or manual_requests
          -> change_events (who triaged it, when)
            -> watch_targets (who added the page to the watchlist, and why)
```

One query answers "where did the text behind this finding come from, who touched it, and how
was it checked?" A reviewer or Layer 2 can use this to reject any finding whose source version
was not validated.

## 8. Data quality and monitoring

The existing paragraph-level checks (empty parse, duplicate numbers, numbering gaps, short
paragraphs, low coverage, same file) stay as they are. This design adds checks at the source and
acquisition level.

| Check | Level | Severity | Why |
| --- | --- | --- | --- |
| Title on page 1 matches the registered title | Acquisition | Error | Catches the wrong file, especially from the inbox |
| Printed date matches the version label | Acquisition | Error | Catches an old version saved under a new label |
| Hash already stored under a different version | Acquisition | Error | Two versions cannot be the same bytes |
| Response was HTML where a PDF was expected | Acquisition | Blocked | A challenge or error page, not a document |
| Source not checked successfully in 2 × `check_every` | Source | Warning, then incident at 4 × | A silent watcher is worse than none: nobody notices a new rule (`G-042`) |
| Manual request open longer than 7 days | Source | Warning | The fallback only works if someone acts on it |
| Share of change events triaged as noise over 30 days | Source | Warning above 50% | The adapter's fact extraction needs fixing |
| Coverage gap in a bank profile | Profile | Warning | Completeness across jurisdictions (`G-044`) |
| Adapter golden tests | Code | Blocks CI | A parser change cannot silently alter paragraph IDs |

`regtrust watch status` shows per target: last successful check, route used, open events, open
manual requests and any breaches. These metrics have an early-warning level and an action level,
and an action-level breach is logged as an incident, the same pattern as change-mode monitoring
(`G-018`, `G-042`).

## 9. Orchestration

The watcher's logic is plain Python functions with a CLI (`regtrust watch run`, `regtrust watch
status`, `regtrust inbox check`), so it works with nothing more than a cron job. On top of that
sits an orchestrator, which adds scheduling, retries, a run history and a UI. Three options were
considered:

| | Plain cron + CLI | Prefect | Dagster |
| --- | --- | --- | --- |
| Model | Scripts on a timer | Python functions as tasks and flows | **Assets**: tables and files as nodes in a graph, each knowing what it is built from |
| Fit for this project | Works, but lineage, history and alerts are hand-built | Good scheduling and retries; lineage is not its focus | Each table in section 7 becomes an asset; quality checks become **asset checks**; the inbox becomes a **sensor**; the lineage graph is drawn by the UI |
| Weight | None | Light | Heavier: a local daemon and web UI |
| Data engineering showcase | Low | Medium | High: it is built around lineage and data quality, the two themes of this design |

**Recommendation: Dagster, running locally on Trang's machine, kept optional** (installed as an
extra, like the agent SDK). The core stays orchestrator-free, so the tests and CI never need
Dagster, and a reader can still run `regtrust watch run` by hand. Running locally also solves the
cloud block in section 4. This is decision 1 for Trang.

Sketch of the asset graph:

```
watchlist.toml ─► watch_targets ─► page_facts ─► change_events ─► (human triage)
                                                                     │
sources.toml ─────────────────────────────────► versions (registered)◄┘
                                                     │
inbox sensor ─► raw_artifacts ◄─ acquisition ladder ◄┘
                     │
                     ▼
               parsed paragraphs ─► paragraph_changes ─► change-mode run (Layer 1)
               (asset checks = quality checks)
```

## 10. Hand-off to Layer 1 change mode

When W6 stores a new version and its diff, it writes a `change_ready` record: `doc_id`,
`from_version`, `to_version`, number of changes by kind, and the acquisition ID. Change mode reads
that record as its trigger (`trigger = "watch"` in the step log) and starts at its step 3a.
Nothing about change mode's own design changes: the watcher only makes step 0 automatic up to the
point where a person registers the version.

## 11. Decisions for Trang

1. **Orchestration:** Dagster (recommended), Prefect, or plain cron. Section 9.
2. **First new regulator:** FCA (recommended: HTML format tests the adapter interface, and it has
   a feed), APRA, or EBA. Section 5.

Smaller choices proposed as defaults, to change in review if needed: check frequency weekly for
pages and daily for feeds; inbox validation errors block ingestion; facts, not pages, are stored.

## 12. Open questions

1. **MAS has no public RSS feed that could be found.** MAS offers email alerts to subscribers.
   An email-to-event bridge (parse the alert emails) would avoid scraping MAS entirely, but needs
   an inbox the watcher can read. Worth checking before building the MAS page target.
2. **MAS's terms of use** allow one personal, non-commercial downloaded copy and prohibit
   caching or reproduction without written permission. The pipeline already keeps documents
   local and uncommitted. If RegTrust were ever offered to a bank, the bank would need its own
   arrangement with each regulator. Recorded in `G-045`.
3. **Consultation papers** (draft rules) are announced on the same pages. Should they become
   versions with status `consultation` (the status already exists) so change mode can give early
   warning, or be noted and ignored until final?
4. **Who triages events (W3) when Trang is away?** In a bank this would be the regulatory
   change team. Here it is one person, which is part of the independence gap in `G-019`.
