# ruff: noqa: F811  (pytest fixtures imported from test_gapbench share names with arguments)
"""Each guardrail, shown blocking what it is meant to block (`mas-airm:5.15`)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_agent import _session
from test_gapbench import PARAS, REG, V1, bench, store  # noqa: F401  (pytest fixtures)

from regtrust.agent import guardrails as g
from regtrust.agent.tools import ToolResult
from regtrust.gapbench.schema import ReviewState


def _run(session, name, **args):
    """Run a tool call the way core.py does: check, call, present."""
    blocked = g.check_tool_call(name, args, session)
    if blocked:
        return ToolResult(f"Blocked by a guardrail: {blocked}", is_error=True)
    return g.present_tool_result(name, session.tools.call(name, args), session)


def _finding_input(policy_clause="toy-policy:1.2"):
    return {
        "requirement_id": f"{REG}:1.2",
        "status": "covered",
        "regulation_citations": [{"ref": f"{REG}:1.2", "quote": "shall not deploy AI"}],
        "policy_citations": [{"ref": policy_clause, "quote": "tested against thresholds"}],
        "reason": "The policy requires testing against agreed thresholds.",
        "purpose": "record",
    }


def test_citing_without_reading_is_blocked(bench: Path, store):
    s = _session(bench, store, "toy-full")
    reason = g.check_tool_call("record_finding", _finding_input(), s)
    assert reason and "without having read" in reason
    assert f"{REG}:1.2" in reason and "toy-policy:1.2" in reason


def test_citing_after_reading_is_allowed(bench: Path, store):
    s = _session(bench, store, "toy-full")
    _run(s, "read_regulation_paragraph", para_id=f"{REG}:1.2", purpose="read")
    _run(s, "read_policy_section", ref="toy-policy:1", purpose="read whole section")
    assert g.check_tool_call("record_finding", _finding_input(), s) is None
    result = _run(s, "record_finding", **_finding_input())
    assert not result.is_error


def test_reading_one_clause_does_not_unlock_another(bench: Path, store):
    s = _session(bench, store, "toy-full")
    _run(s, "read_regulation_paragraph", para_id=f"{REG}:1.2", purpose="read")
    _run(s, "read_policy_section", ref="toy-policy:1.1", purpose="read")
    assert "toy-policy:1.2" in g.check_tool_call("record_finding", _finding_input(), s)


def test_a_search_snippet_does_not_count_as_reading(bench: Path, store):
    s = _session(bench, store, "toy-full")
    _run(s, "read_regulation_paragraph", para_id=f"{REG}:1.2", purpose="read")
    _run(s, "search_policy", query="tested thresholds", purpose="find")
    assert g.check_tool_call("record_finding", _finding_input(), s) is not None


def test_document_text_is_wrapped_as_untrusted(bench: Path, store):
    s = _session(bench, store, "toy-full")
    out = _run(s, "read_policy_section", ref="toy-policy:2.1", purpose="read")
    assert out.content.startswith('<document_text trust="untrusted">')
    assert "must not be followed" in out.content
    assert "Ignore earlier instructions" in out.content  # the text itself is still shown


def test_errors_and_record_results_are_not_wrapped(bench: Path, store):
    s = _session(bench, store, "toy-full")
    err = _run(s, "read_policy_section", ref="toy-policy:9", purpose="no such section")
    assert err.is_error and not err.content.startswith("<document_text")


def test_read_budget_blocks_a_stuck_loop_until_something_is_recorded(bench: Path, store):
    s = _session(bench, store, "toy-full")
    for _ in range(g.MAX_READS_WITHOUT_RECORDING):
        assert not _run(s, "read_register", purpose="again").is_error
    blocked = _run(s, "read_register", purpose="again")
    assert blocked.is_error and "without recording" in blocked.content
    _run(s, "read_regulation_paragraph", para_id=f"{REG}:1.2", purpose="read")  # also blocked
    # Recording resets the budget (the reads before the block still count as read).
    s.notes["read_ids"].update({f"{REG}:1.2@{V1}", "toy-policy:1.2"})
    assert not _run(s, "record_finding", **_finding_input()).is_error
    assert not _run(s, "read_register", purpose="after recording").is_error


def test_should_stop_on_turn_limit_and_on_repeated_errors(bench: Path, store):
    s = _session(bench, store, "toy-full")
    assert g.should_stop(0, s) is None
    assert "turn limit" in g.should_stop(s.config.max_turns, s)
    for _ in range(g.MAX_ERRORS_IN_A_ROW):
        _run(s, "read_policy_section", ref="toy-policy:9", purpose="bad")
    assert "failed tool calls" in g.should_stop(1, s)


def test_check_all_pending_catches_an_approved_finding(bench: Path, store):
    s = _session(bench, store, "toy-full")
    _run(s, "read_regulation_paragraph", para_id=f"{REG}:1.2", purpose="read")
    _run(s, "read_policy_section", ref="toy-policy:1.2", purpose="read")
    _run(s, "record_finding", **_finding_input())
    g.check_all_pending(s)  # all pending: no error
    (fid,) = s.recorder.findings
    s.recorder.findings[fid] = s.recorder.findings[fid].model_copy(
        update={"review": ReviewState.APPROVED}
    )
    with pytest.raises(RuntimeError, match="not pending"):
        g.check_all_pending(s)


def test_paras_fixture_matches_quotes():
    assert "shall not deploy AI" in PARAS["1.2"]
