"""The data behind every report and dashboard view (G-054).

One rule above all: a finding reaches a report only when its latest review decision is
`approved` or `edited` (G-013). Pending and rejected findings are counted, so the reader can see
how much is still unreviewed, but they never appear as results.

Plain code, no AI. The Streamlit app only draws what this module returns.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ..gapbench.cases import DEFAULT_ROOT, load_case, prepare
from ..gapbench.ranking import tier
from ..gapbench.schema import ReviewState, RunOutput, Severity, Status
from ..gapbench.score import Report, score
from ..pipeline.store import Store
from ..review.log import ReviewLog, finding_risk

STATUS_ORDER = [Status.COVERED, Status.PARTLY_COVERED, Status.MISSING]
NO_CLAUSE = "No policy clause"


@dataclass(frozen=True)
class ReportRow:
    """One approved finding, flattened for charts and tables."""

    finding_id: str
    requirement_id: str
    regulation_part: str
    policy_area: str
    status: Status
    risk: Severity
    tier: int
    reason: str
    reviewer: str
    edited: bool


@dataclass
class TrustStrip:
    """What a reader needs to judge how far to rely on the numbers."""

    findings_total: int
    approved: int
    edited: int
    rejected: int
    pending: int
    benchmark_case: str | None = None
    benchmark_passed: bool | None = None
    status_accuracy: float | None = None
    gap_recall: float | None = None
    regulation: str = ""
    regulation_version: str = ""
    ingested_at: datetime | None = None
    run_started: datetime | None = None

    @property
    def decided_share(self) -> float:
        done = self.approved + self.edited + self.rejected
        return done / self.findings_total if self.findings_total else 0.0

    @property
    def overturn_rate(self) -> float | None:
        """Share of decided findings a person edited or rejected: the agent's error rate as
        reviewers see it (G-018)."""
        done = self.approved + self.edited + self.rejected
        return (self.edited + self.rejected) / done if done else None


@dataclass
class ReportData:
    run: RunOutput
    rows: list[ReportRow]
    trust: TrustStrip
    benchmark: Report | None = None
    baseline: Report | None = None
    regulation_parts: list[str] = field(default_factory=list)
    policy_areas: list[str] = field(default_factory=list)

    # ---- aggregates the charts use -----------------------------------------------------------

    def headline(self) -> str:
        if not self.rows:
            return "No findings have been approved yet, so there is nothing to report."
        n = len(self.rows)
        c = Counter(r.status for r in self.rows)
        t1 = sum(1 for r in self.rows if r.tier == 1)
        gaps = c[Status.PARTLY_COVERED] + c[Status.MISSING]
        return (
            f"{c[Status.COVERED]} of {n} approved obligations are fully covered; "
            f"{gaps} are gaps ({c[Status.MISSING]} missing), and {t1} of those need action first."
        )

    def heatmap(self) -> list[dict]:
        """Regulation part x policy area: the count and the worst status in each cell."""
        cells: dict[tuple[str, str], list[Status]] = {}
        for r in self.rows:
            cells.setdefault((r.regulation_part, r.policy_area), []).append(r.status)
        return [
            {
                "regulation_part": part,
                "policy_area": area,
                "count": len(sts),
                "worst": max(sts, key=STATUS_ORDER.index).value,
            }
            for (part, area), sts in cells.items()
        ]

    def by_part(self) -> list[dict]:
        """Obligations per regulation part and status (treemap)."""
        c = Counter((r.regulation_part, r.status.value) for r in self.rows)
        return [{"regulation_part": p, "status": s, "count": n} for (p, s), n in c.items()]

    def gaps_by_tier(self) -> list[dict]:
        c = Counter((r.tier, r.status.value) for r in self.rows if r.status.is_gap)
        return [{"tier": f"Tier {t}", "status": s, "count": n} for (t, s), n in sorted(c.items())]

    def agent_trust(self) -> list[dict]:
        """Gap recall and precision of this run and of the no-AI baseline, on the same case."""
        out = []
        runs = (("This run", self.benchmark), ("All covered (no-AI baseline)", self.baseline))
        for label, rep in runs:
            if rep is None:
                continue
            for m in rep.metrics:
                if (
                    m.name in ("gap_recall", "gap_precision", "status_accuracy")
                    and m.value is not None
                ):
                    out.append({"run": label, "metric": m.name, "value": m.value})
        return out


def _part_labels(store: Store, doc_id: str, version: str) -> dict[str, str]:
    """Top-level paragraph number -> a readable label, from the section headings in the store.
    Where the parser did not catch a heading (G-030), the label is 'Paragraph N'."""
    labels: dict[str, str] = {}
    paras = store.paragraphs(doc_id, version)
    for p in paras:
        top = p.number.split(".")[0]
        head = (p.section or "").split(" > ")[0]
        m = re.match(r"^(\d+)\s+(.+)$", head)
        if m and m.group(1) == top and top not in labels:
            labels[top] = f"{top} {m.group(2).strip().capitalize()}"
    # Second chance: a heading the parser glued onto the end of the previous paragraph, such as
    # "... favour anonymity. 6 CUSTOMER DUE DILIGENCE (“CDD”) Anonymous or ..." (G-030).
    for p in paras:
        for num, title in re.findall(r"\b(\d{1,2}) ([A-Z][A-Z ,\-]{5,}[A-Z])\b", p.text):
            if num not in labels:
                labels[num] = f"{num} {title.strip().capitalize()}"
    return labels


def build(
    run: RunOutput,
    reviews: ReviewLog,
    store: Store,
    *,
    with_benchmark: bool = True,
    root: Path = DEFAULT_ROOT,
):
    """Everything a report needs for one run. Only approved or edited findings become rows."""
    loaded = load_case(run.case_id, root)
    case = loaded.case
    if case.regulation is None or case.regulation_version is None:
        raise ValueError(f"{case.case_id}: reporting covers full-review runs for now")
    clauses = {c.clause_id: c for c in loaded.policy.clauses}
    risk = finding_risk(run, root)
    latest = reviews.latest(run.run_id)
    labels = _part_labels(store, case.regulation, case.regulation_version)

    rows: list[ReportRow] = []
    counts = Counter()
    for f in run.findings:
        decision, status, reason, who = latest.get(
            f.finding_id, (ReviewState.PENDING, f.status, f.reason, None)
        )
        counts[decision] += 1
        if decision not in (ReviewState.APPROVED, ReviewState.EDITED):
            continue
        para = f.requirement_id.split(":", 1)[1].split("(")[0]
        top = para.split(".")[0]
        cited = [clauses.get(c.ref) for c in f.policy_citations]
        areas = sorted({c.section for c in cited if c and c.section})
        rows.append(
            ReportRow(
                finding_id=f.finding_id,
                requirement_id=f.requirement_id,
                regulation_part=labels.get(top, f"Paragraph {top}"),
                policy_area=areas[0] if areas else NO_CLAUSE,
                status=status,
                risk=risk[f.finding_id],
                tier=tier(risk[f.finding_id], status),
                reason=reason,
                reviewer=who or "",
                edited=decision is ReviewState.EDITED,
            )
        )

    versions = {v: (st, at) for v, st, at in _versions(store, case.regulation)}
    trust = TrustStrip(
        findings_total=len(run.findings),
        approved=counts[ReviewState.APPROVED],
        edited=counts[ReviewState.EDITED],
        rejected=counts[ReviewState.REJECTED],
        pending=counts[ReviewState.PENDING],
        regulation=case.regulation,
        regulation_version=case.regulation_version,
        ingested_at=versions.get(case.regulation_version, (None, None))[1],
        run_started=run.started_at,
    )

    benchmark = baseline = None
    if with_benchmark:
        from ..gapbench.baselines import all_covered_run

        prepared = prepare(loaded, store)
        from ..gapbench.score import load_thresholds

        th = load_thresholds(root)
        benchmark = score(run, prepared, th)
        baseline = score(all_covered_run(prepared), prepared, th)
        trust.benchmark_case = case.case_id
        trust.benchmark_passed = benchmark.passed
        m = {x.name: x.value for x in benchmark.metrics}
        trust.status_accuracy = m.get("status_accuracy")
        trust.gap_recall = m.get("gap_recall")

    order = sorted({r.regulation_part for r in rows}, key=lambda s: _num(s))
    areas = sorted({r.policy_area for r in rows}, key=lambda s: (s == NO_CLAUSE, _num(s), s))
    return ReportData(run, rows, trust, benchmark, baseline, order, areas)


def _num(label: str) -> float:
    m = re.match(r"^(?:Paragraph )?(\d+)", label)
    return float(m.group(1)) if m else 1e9


def _versions(store: Store, doc_id: str):
    return store.con.execute(
        "SELECT version, status, ingested_at FROM versions WHERE doc_id = ?", [doc_id]
    ).fetchall()
