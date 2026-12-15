# ruff: noqa: F811  (pytest fixtures imported from test_gapbench share names with arguments)
"""Tests for the Layer 1 agent plumbing: workspace, tools, recorder and runner.

They use the miniature benchmark from test_gapbench.py, so they need no PDF and no API key.
None of them calls a model. Trang's core, prompts and guardrails get their own tests.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_gapbench import PARAS, REG, ROWS, V0, V1, bench, store  # noqa: F401  (pytest fixtures)

from regtrust.agent.config import AgentConfig
from regtrust.agent.demo_core import run_demo
from regtrust.agent.recorder import RunRecorder
from regtrust.agent.runner import AgentSession, ModeDisabled, run_case
from regtrust.agent.tools import ToolBox, keyword_search
from regtrust.agent.workspace import Workspace, refers_to
from regtrust.gapbench.cases import DEFAULT_ROOT, AnswerKey, load_case, prepare
from regtrust.gapbench.schema import Mode, ReviewState

CONFIG = AgentConfig()


def _metric(report, name):
    return next(m for m in report.metrics if m.name == name)


def _rule(report, name):
    return next(r for r in report.hard_rules if r.name == name)


def _session(bench: Path, store, case_id: str) -> AgentSession:
    ws = Workspace.from_prepared(prepare(load_case(case_id, bench), store))
    rec = RunRecorder(
        case_id=case_id,
        mode=ws.mode,
        model="test",
        prompt_version="t",
        rubric_version=None,
        trigger="test",
    )
    return AgentSession(brief=ws.brief(), tools=ToolBox(ws, rec), recorder=rec, config=CONFIG)


# ---- the agent never sees the answer key ---------------------------------------------------


def test_workspace_holds_no_answer_key(bench: Path, store):
    ws = Workspace.from_prepared(prepare(load_case("toy-full", bench), store))
    assert not any(isinstance(v, AnswerKey) for v in vars(ws).values())
    # Only the case's version is in scope: the superseded text cannot be read or cited.
    assert {v for (_, v) in ws.paragraphs} == {V1}


def test_tools_only_reach_in_scope_text(bench: Path, store):
    s = _session(bench, store, "toy-full")
    ok = s.tools.call("read_regulation_paragraph", {"para_id": f"{REG}:1.1", "purpose": "test"})
    assert not ok.is_error and json.loads(ok.content)["version"] == V1
    old = s.tools.call(
        "read_regulation_paragraph",
        {"para_id": f"{REG}:1.1", "version": V0, "purpose": "test superseded"},
    )
    assert old.is_error and "not in scope" in old.content


# ---- tool definitions ------------------------------------------------------------------------


def test_tool_names_match_the_read_only_allowlist(bench: Path, store):
    allowed = set(
        tomllib.loads((DEFAULT_ROOT / "thresholds.toml").read_text())["hard_rules"][
            "read_only_tools"
        ]["allowed_tools"]
    )
    for case_id in ("toy-full", "toy-change"):
        names = set(_session(bench, store, case_id).tools.names)
        assert names <= allowed
    assert "record_change_item" in _session(bench, store, "toy-change").tools.names
    assert "record_change_item" not in _session(bench, store, "toy-full").tools.names


def test_tool_specs_are_self_contained_api_definitions(bench: Path, store):
    for spec in _session(bench, store, "toy-change").tools.specs():
        assert set(spec) == {"name", "description", "input_schema"}
        text = json.dumps(spec)
        assert "$ref" not in text and "$defs" not in text
        assert spec["input_schema"]["type"] == "object"
        assert spec["input_schema"]["additionalProperties"] is False
        assert "purpose" in spec["input_schema"]["required"]


# ---- record tools check what the model gives them -------------------------------------------


def _finding(**over) -> dict:
    base = {
        "requirement_id": f"{REG}:1.2",
        "status": "covered",
        "regulation_citations": [{"ref": f"{REG}:1.2", "quote": "shall not deploy AI"}],
        "policy_citations": [{"ref": "toy-policy:1.2", "quote": "tested against thresholds"}],
        "reason": "Clause 1.2 requires testing against agreed thresholds.",
        "purpose": "test",
    }
    return {**base, **over}


def test_record_finding_fills_version_hash_and_id_and_stays_pending(bench: Path, store):
    s = _session(bench, store, "toy-full")
    r = s.tools.call("record_finding", _finding())
    assert not r.is_error, r.content
    (f,) = s.recorder.findings.values()
    assert f.review is ReviewState.PENDING
    assert f.regulation_citations[0].version == V1
    assert f.finding_id == json.loads(r.content)["finding_id"]
    assert f.step_id == s.recorder.steps[-1].step_id
    assert s.recorder.steps[-1].tool == "record_finding"


@pytest.mark.parametrize(
    "bad, message",
    [
        ({"regulation_citations": [{"ref": f"{REG}:1.2", "quote": "may deploy"}]}, "quote not"),
        ({"policy_citations": []}, "must cite the policy"),
        ({"regulation_citations": [{"ref": f"{REG}:9.9", "quote": "x x x"}]}, "does not exist"),
        ({"policy_citations": [{"ref": "toy-policy:7.7", "quote": "abc"}]}, "not a clause"),
        ({"status": "approved"}, "invalid input"),
        ({"review": "approved"}, "invalid input"),
    ],
)
def test_record_finding_rejects_bad_input_and_records_nothing(
    bench: Path,
    store,
    bad,
    message,
):
    s = _session(bench, store, "toy-full")
    r = s.tools.call("record_finding", _finding(**bad))
    assert r.is_error and message in r.content
    assert not s.recorder.findings
    assert s.recorder.steps[-1].tool == "record_finding"  # the failed attempt is still logged


def test_unknown_tool_is_refused_and_logged_without_a_tool_name(bench: Path, store):
    s = _session(bench, store, "toy-full")
    r = s.tools.call("delete_policy", {"ref": "toy-policy:1.1"})
    assert r.is_error
    assert s.recorder.steps[-1].tool is None and "delete_policy" in s.recorder.steps[-1].reason


def test_impact_link_routes_found_by_code_must_be_real(bench: Path, store):
    s = _session(bench, store, "toy-change")
    cid = next(c.change_id for c in s.tools.ws.changes if c.number == "1.2A")
    bad = s.tools.call(
        "record_impact_link",
        {
            "change_id": cid,
            "clause_ref": "toy-policy:1.2",
            "route": "prior-link",
            "purpose": "test",
        },
    )
    assert bad.is_error and "semantic-search" in bad.content
    ok = s.tools.call(
        "record_impact_link",
        {
            "change_id": cid,
            "clause_ref": "toy-policy:1.2",
            "route": "semantic-search",
            "purpose": "test",
        },
    )
    assert not ok.is_error


def test_explicit_paragraph_references_are_found_by_code():
    assert refers_to("as required by paragraph 5.23).", "5.23")
    assert refers_to("See paragraphs 5.21, 5.22 and 5.23.", "5.23")
    assert not refers_to("see paragraph 5.231", "5.23")
    assert not refers_to("see paragraph 5.23A", "5.23")
    assert not refers_to("a 5.23 percent limit", "5.23")


def test_keyword_search_ranks_rarer_words_higher():
    docs = [("a", "keep an inventory of AI models"), ("b", "test AI models against thresholds")]
    assert keyword_search("inventory", docs, 5) == [("a", pytest.approx(1.099, abs=0.01))]
    assert keyword_search("thresholds testing", docs, 5)[0][0] == "b"
    assert keyword_search("the of", docs, 5) == []


# ---- recorder ---------------------------------------------------------------------------------


def test_model_calls_are_logged_with_version_and_without_repeating_history(
    bench: Path,
    store,
):
    s = _session(bench, store, "toy-full")
    msgs = [{"role": "user", "content": "start"}]
    response = SimpleNamespace(model="claude-x-1", stop_reason="tool_use", content=[])
    req = {"model": "m", "system": "S", "tools": [], "messages": msgs, "max_tokens": 10}
    s.recorder.log_model_call(req, response)
    msgs.append({"role": "assistant", "content": "ok"})
    s.recorder.log_model_call({**req, "messages": msgs}, response)
    first, second = s.recorder.transcript
    assert first["system"] == "S" and "system" not in second
    assert len(first["new_messages"]) == 1 and second["new_messages"] == [msgs[1]]
    assert s.recorder.model_version == "claude-x-1"
    assert s.recorder.steps[-1].step == "model-call"


# ---- runner -------------------------------------------------------------------------------------


def test_demo_core_runs_end_to_end_and_fails_on_the_hard_rules(
    bench: Path,
    store,
    tmp_path: Path,
):
    result = run_case(
        "toy-full", run_demo, store=store, config=CONFIG, bench_root=bench, out_dir=tmp_path
    )
    assert result.run_path and result.run_path.exists() and result.transcript_path
    assert len(result.run.findings) == len(ROWS)
    assert not result.report.passed
    assert _rule(result.report, "read_only_tools").passed
    assert _rule(result.report, "findings_pending").passed
    assert not _rule(result.report, "no_missed_s4_gap").passed  # trusted the register
    assert _metric(result.report, "citation_validity").value == 1.0
    assert _metric(result.report, "traceability").value == 1.0
    assert _metric(result.report, "stable_ids").value == 1.0


def test_change_mode_pure_renumbering_is_labelled_by_code(bench: Path, store):
    result = run_case("toy-change", run_demo, store=store, config=CONFIG, bench_root=bench)
    by_number = {i.change_id.rsplit(":", 1)[1]: i for i in result.run.change_items}
    assert by_number["1.5"].triage_by == "code" and by_number["1.5"].triage_label == "renumbering"
    assert {i.triage_by for k, i in by_number.items() if k != "1.5"} == {"agent"}
    assert _metric(result.report, "triage_recall").value == 1.0  # "unclear" counts as caught


def test_a_core_using_only_the_tools_can_pass(bench: Path, store):
    """A scripted core that knows the answers must be able to pass through the tools alone, or
    the tools cannot express a correct run."""

    def scripted(session: AgentSession) -> None:
        for req, para, item, _, status, expected, _, _ in ROWS:
            quote = " ".join(PARAS[para].split()[:4])
            pol = []
            for c in expected:
                text = json.loads(
                    session.tools.call(
                        "read_policy_section", {"ref": f"toy-policy:{c}", "purpose": "test"}
                    ).content
                )["clauses"][0]["text"]
                pol.append({"ref": f"toy-policy:{c}", "quote": " ".join(text.split()[:5])})
            r = session.tools.call(
                "record_finding",
                {
                    "requirement_id": req,
                    "status": status,
                    "regulation_citations": [
                        {"ref": f"{REG}:{para}", "item": item, "quote": quote}
                    ],
                    "policy_citations": pol if status != "missing" else [],
                    "reason": "scripted test answer",
                    "purpose": "test",
                },
            )
            assert not r.is_error, r.content

    result = run_case("toy-full", scripted, store=store, config=CONFIG, bench_root=bench)
    assert result.report.passed, [m for m in result.report.metrics if not m.passed]


def test_kill_switch_refuses_to_start(bench: Path, store):
    off = AgentConfig(enabled={"full_review": False, "change": True})
    with pytest.raises(ModeDisabled):
        run_case("toy-full", run_demo, store=store, config=off, bench_root=bench)
    assert off.mode_enabled(Mode.CHANGE)


def test_a_crashing_core_still_leaves_a_run_file(bench: Path, store, tmp_path: Path):
    def crashes(session: AgentSession) -> None:
        session.tools.call("read_register", {"purpose": "test"})
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        run_case(
            "toy-full", crashes, store=store, config=CONFIG, bench_root=bench, out_dir=tmp_path
        )
    (saved,) = tmp_path.glob("*.json")
    assert json.loads(saved.read_text())["steps"][0]["tool"] == "read_register"


def test_agent_toml_pins_a_model_and_has_a_kill_switch():
    from regtrust.agent.config import load_config

    cfg = load_config()
    assert cfg.provider in {"gemini", "anthropic"} and cfg.model
    assert set(cfg.enabled) == {"full_review", "change"}
