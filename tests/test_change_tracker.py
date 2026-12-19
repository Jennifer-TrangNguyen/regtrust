"""Regulatory change track: change list, stage moves and the weekly digest (G-063)."""

from __future__ import annotations

from datetime import date, datetime

import pytest
from test_gapbench import PARAS, REG, V0, V1, _paragraphs

from regtrust.changes.tracker import (
    ChangeTracker,
    Stage,
    change_list_rows,
    digest,
    item_id,
    render_digest,
)
from regtrust.cli import main
from regtrust.pipeline import Store
from regtrust.pipeline.models import ParsedDocument, SourceVersion, VersionStatus

OLD = {
    **PARAS,
    "1.1": "A bank must keep an inventory.",
    "1.2": "A bank shall not deploy AI without testing it.",
    "1.3": "A bank should keep records.",
}
NEW = {**PARAS, "1.5": "A bank must report material AI incidents to the Authority."}


@pytest.fixture
def store() -> Store:
    s = Store(":memory:")
    for version, status, texts in [
        (V0, VersionStatus.SUPERSEDED, OLD),
        (V1, VersionStatus.IN_FORCE, NEW),
    ]:
        s.save_version(
            ParsedDocument(
                doc_id=REG,
                version=version,
                sha256=version,
                page_count=1,
                paragraphs=_paragraphs(version, texts),
            ),
            SourceVersion(label=version, status=status, url="https://example.invalid"),
        )
    return s


def iid(number: str) -> str:
    return item_id(REG, V0, V1, number)


def at(day: int) -> datetime:
    return datetime(2026, 12, day, 9)


@pytest.fixture
def tracker(store):
    with ChangeTracker() as t:
        t.scan(store, REG, at=at(1))
        yield t


def test_scan_lists_each_changed_paragraph_once(store, tracker):
    assert sorted(it.number for it in tracker.items()) == ["1.1", "1.2", "1.3", "1.5"]
    assert tracker.scan(store, REG) == []  # scanning again adds nothing
    assert all(it.stage is Stage.SPOTTED for it in tracker.items())


def test_every_move_names_a_person(tracker):
    for who in ("", "agent", "Claude"):
        with pytest.raises(ValueError, match="name of the person"):
            tracker.triage(iid("1.1"), who, True)


def test_not_applicable_closes_with_a_reason(tracker):
    with pytest.raises(ValueError, match="reason"):
        tracker.triage(iid("1.3"), "Trang", False)
    tracker.triage(iid("1.3"), "Trang", False, reason="Applies to banks only", at=at(2))
    it = tracker.item(iid("1.3"))
    assert it.stage is Stage.CLOSED and it.applies is False and it.reason == "Applies to banks only"


def test_tier_3_closes_after_assessment_others_need_a_plan(tracker):
    tracker.triage(iid("1.2"), "Trang", True)
    tracker.assess(iid("1.2"), "Trang", "S2", "covered", note="Clause 4.1 already requires it")
    assert tracker.item(iid("1.2")).tier == 3
    with pytest.raises(ValueError, match="no plan"):
        tracker.approve_plan(iid("1.2"), "Trang", "Ana Lim", date(2027, 1, 31))
    with pytest.raises(ValueError, match="reason"):
        tracker.close_item(iid("1.2"), "Trang")
    tracker.close_item(iid("1.2"), "Trang", note="Covered by clause 4.1")
    assert tracker.item(iid("1.2")).stage is Stage.CLOSED

    tracker.triage(iid("1.1"), "Trang", True)
    with pytest.raises(ValueError, match="clauses"):
        tracker.assess(iid("1.1"), "Trang", "S2", "missing")
    tracker.assess(iid("1.1"), "Trang", "S2", "missing", clauses="2.3")
    assert tracker.item(iid("1.1")).tier == 2
    with pytest.raises(ValueError, match="only after it is implemented"):
        tracker.close_item(iid("1.1"), "Trang", note="done")


def test_tier_1_needs_a_second_person_to_close(tracker):
    i = iid("1.5")
    tracker.triage(i, "Trang", True)
    tracker.assess(i, "Trang", "S4", "missing", clauses="none")
    tracker.approve_plan(i, "Trang", "Ana Lim", date(2027, 1, 31))
    with pytest.raises(ValueError, match="evidence"):
        tracker.implement(i, "Ana Lim", " ")
    tracker.implement(i, "Ana Lim", "Policy v3.2 clause 7.4 added")
    with pytest.raises(ValueError, match="second person"):
        tracker.close_item(i, "ana lim")
    tracker.close_item(i, "Trang")
    assert tracker.item(i).stage is Stage.CLOSED


def test_send_back_and_revise_due_keep_history(tracker):
    i = iid("1.1")
    tracker.triage(i, "Trang", True, at=at(2))
    tracker.assess(i, "Trang", "S3", "partly-covered", clauses="2.3", at=at(2))
    tracker.approve_plan(i, "Trang", "Ana Lim", date(2026, 12, 10), at=at(3))
    tracker.implement(i, "Ana Lim", "Draft only", at=at(8))
    with pytest.raises(ValueError, match="reason"):
        tracker.send_back(i, "Trang", "")
    tracker.send_back(i, "Trang", "Evidence is a draft, not the approved policy", at=at(9))
    assert tracker.item(i).stage is Stage.PLANNED
    with pytest.raises(ValueError, match="explanation"):
        tracker.revise_due(i, "Ana Lim", date(2026, 12, 20), "")
    tracker.revise_due(i, "Ana Lim", date(2026, 12, 20), "Board approval moved", at=at(9))
    it = tracker.item(i)
    assert it.due == date(2026, 12, 20) and it.due_revisions == 1 and it.days_extended == 10
    assert [m.action for m in it.moves] == [
        "triage",
        "assess",
        "approve-plan",
        "implement",
        "send-back",
        "revise-due",
    ]


def test_summary_is_one_short_line(tracker):
    with pytest.raises(ValueError, match="25 words"):
        tracker.summarise(iid("1.5"), "Trang", "word " * 26)
    tracker.summarise(iid("1.5"), "Trang", "New duty to report material AI incidents to MAS")
    rows = change_list_rows(tracker.items())
    row = next(r for r in rows if r["paragraph"] == "1.5")
    assert row["what changed"].startswith("New duty") and row["stage"] == "spotted"


def test_digest_sections(tracker):
    tracker.triage(iid("1.3"), "Trang", False, reason="Banks only", at=at(15))
    i = iid("1.1")
    tracker.triage(i, "Trang", True, at=at(2))
    tracker.assess(i, "Trang", "S3", "missing", clauses="2.3", at=at(2))
    tracker.approve_plan(i, "Trang", "Ana Lim", date(2026, 12, 10), at=at(3))
    tracker.revise_due(i, "Ana Lim", date(2026, 12, 14), "Waiting on IT", at=at(9))
    tracker.escalate(i, "Trang", "risk-committee", "Tier 1 and overdue", at=at(16))
    tracker.triage(iid("1.5"), "Trang", True, at=at(16))

    d = digest(tracker.items(), as_of=date(2026, 12, 18))
    assert d.new == []  # all spotted on 1 Dec, before this week
    assert {(it.number, m.stage_to) for it, m in d.moved} == {
        ("1.3", Stage.CLOSED),
        ("1.5", Stage.TRIAGED),
    }
    assert [it.number for it in d.overdue] == ["1.1"]
    assert d.overdue[0].overdue_days(d.as_of) == 4
    assert [it.number for it in d.escalated] == ["1.1"]
    assert [it.number for it in d.closed] == ["1.3"]
    assert d.open_by_stage["plan-approved"] == 1 and d.avg_days_extended == 4.0

    text = render_digest(d)
    assert "## Overdue (1)" in text and "date revised 1 times" in text
    assert "escalated to risk-committee" in text and "does not apply. Banks only" in text


def test_cli_round_trip(tmp_path, store, capsys):
    # The CLI opens files under --data; seed the tracker directly, then drive it by command.
    with ChangeTracker(tmp_path / "changes.duckdb") as t:
        t.scan(store, REG)
    base = ["--data", str(tmp_path), "change"]
    assert main([*base, "triage", iid("1.5"), "--by", "Trang", "--applies", "yes"]) == 0
    assert main([*base, "triage", iid("1.5"), "--by", "Trang", "--applies", "yes"]) == 1
    assert "refused" in capsys.readouterr().out
    assert main([*base, "list", "--csv", str(tmp_path / "list.csv")]) == 0
    assert (tmp_path / "list.csv").read_text().startswith("regulation,paragraph,change")
    assert main([*base, "digest", "--as-of", "2026-12-31"]) == 0
    assert "# Regulatory change digest" in capsys.readouterr().out
