"""Demo data for the dashboard, clearly marked as such.

The demo takes the GapBench reference run for a case (a copy of the answer key, standing in for
a good agent run) and records decisions from a reviewer named "Demo reviewer (simulated)". The
dashboard shows a banner whenever demo data is on screen. These decisions are not a person's
approval and must never be presented as one (G-013, G-054).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from ..gapbench.baselines import oracle_run
from ..gapbench.cases import load_case, prepare
from ..gapbench.schema import RunOutput
from ..pipeline.store import Store
from ..review.log import ReviewLog

DEMO_REVIEWER = "Demo reviewer (simulated)"
DEMO_CASE = "kb-aml-life-full"


def demo_run(store: Store, case_id: str = DEMO_CASE) -> RunOutput:
    return oracle_run(prepare(load_case(case_id), store))


def demo_reviews(run: RunOutput, reviews: ReviewLog) -> None:
    """Approve most findings, reject one, edit one and leave two pending, so every part of the
    dashboard (pending counts, overturn rate) has something to show."""
    start = datetime(2026, 12, 19, 9, 0)
    findings = sorted(run.findings, key=lambda f: f.requirement_id)
    for i, f in enumerate(findings):
        at = start + timedelta(minutes=3 * i)
        if i in (2, 9):
            continue  # left pending
        if i == 5:
            reviews.decide(
                run,
                f.finding_id,
                "rejected",
                DEMO_REVIEWER,
                note="Demo: reason does not quote the policy clause.",
                at=at,
            )
        elif i == 7:
            reviews.decide(
                run,
                f.finding_id,
                "edited",
                DEMO_REVIEWER,
                reason=f.reason + " (Demo edit: reviewer tightened the wording.)",
                at=at,
            )
        else:
            reviews.decide(run, f.finding_id, "approved", DEMO_REVIEWER, at=at)
