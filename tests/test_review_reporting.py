"""Review log and reporting data: approved findings only (G-013, G-054, G-062)."""

from __future__ import annotations

from datetime import datetime

import pytest
from test_gapbench import bench, store  # noqa: F401  (fixtures: toy benchmark and store)

from regtrust.gapbench.baselines import oracle_run
from regtrust.gapbench.cases import load_case, prepare
from regtrust.gapbench.schema import ReviewState, Status
from regtrust.reporting.data import build
from regtrust.review.log import ReviewLog


@pytest.fixture
def run(bench, store):  # noqa: F811
    return oracle_run(prepare(load_case("toy-full", bench), store))


def test_reviewer_must_be_a_named_person(run):
    f = run.findings[0]
    with ReviewLog() as log:
        for who in ("", "  ", "agent", "Claude", "code"):
            with pytest.raises(ValueError, match="name of the person"):
                log.decide(run, f.finding_id, "approved", who)


def test_rejection_needs_a_note_and_edit_must_change_something(run):
    f = run.findings[0]
    with ReviewLog() as log:
        with pytest.raises(ValueError, match="note"):
            log.decide(run, f.finding_id, "rejected", "Trang")
        with pytest.raises(ValueError, match="must change"):
            log.decide(run, f.finding_id, "edited", "Trang")
        with pytest.raises(ValueError, match="only an edit"):
            log.decide(run, f.finding_id, "approved", "Trang", status="missing")
        with pytest.raises(ValueError, match="not a finding"):
            log.decide(run, "fnd:nope", "approved", "Trang")
        with pytest.raises(ValueError):
            log.decide(run, f.finding_id, "pending", "Trang")


def test_latest_decision_wins_and_history_is_kept(run):
    f = run.findings[0]
    with ReviewLog() as log:
        log.decide(run, f.finding_id, "approved", "Trang", at=datetime(2026, 12, 1))
        log.decide(
            run, f.finding_id, "rejected", "Trang", note="wrong clause", at=datetime(2026, 12, 2)
        )
        assert log.latest(run.run_id)[f.finding_id][0] is ReviewState.REJECTED
        assert [h[0] for h in log.history(run.run_id, f.finding_id)] == ["approved", "rejected"]


def test_queue_is_ordered_and_never_filtered(run, bench):  # noqa: F811
    with ReviewLog() as log:
        log.decide(run, run.findings[0].finding_id, "approved", "Trang")
        q = log.queue(run, bench)
    assert len(q) == len(run.findings)
    assert q[-1].decision is ReviewState.APPROVED  # decided items sink to the end
    pending = [x for x in q if x.decision is ReviewState.PENDING]
    assert [x.tier for x in pending] == sorted(x.tier for x in pending)


def test_report_contains_only_approved_or_edited_findings(run, bench, store):  # noqa: F811
    fs = run.findings
    with ReviewLog() as log:
        log.decide(run, fs[0].finding_id, "approved", "Trang")
        log.decide(run, fs[1].finding_id, "rejected", "Trang", note="bad citation")
        new = Status.MISSING if fs[2].status is not Status.MISSING else Status.COVERED
        log.decide(run, fs[2].finding_id, "edited", "Trang", status=new)
        data = build(run, log, store, root=bench)
    ids = {r.finding_id for r in data.rows}
    assert ids == {fs[0].finding_id, fs[2].finding_id}
    assert next(r for r in data.rows if r.finding_id == fs[2].finding_id).status is new
    t = data.trust
    assert (t.approved, t.edited, t.rejected) == (1, 1, 1)
    assert t.pending == len(fs) - 3
    assert t.overturn_rate == pytest.approx(2 / 3)
    assert t.benchmark_passed is True  # the oracle run passes its own case


def test_nothing_approved_means_nothing_reported(run, bench, store):  # noqa: F811
    with ReviewLog() as log:
        data = build(run, log, store, root=bench, with_benchmark=False)
    assert data.rows == [] and data.heatmap() == [] and data.gaps_by_tier() == []
    assert "nothing to report" in data.headline()
    assert data.trust.pending == len(run.findings)
