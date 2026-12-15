# ruff: noqa: F811  (pytest fixtures imported from test_gapbench share names with arguments)
"""Tests for the agent core (core.py, prompts.py, llm.py) with a scripted fake model.

No API key and no network: a fake provider is added to `llm.PROVIDERS` and plays back a fixed
list of replies, the way a real model would answer. This tests the LOOP, not the model's
judgement; GapBench with a real model tests the judgement.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_gapbench import PARAS, REG, ROWS, V1, bench, store  # noqa: F401  (pytest fixtures)

from regtrust.agent import core, llm, prompts
from regtrust.agent.config import AgentConfig
from regtrust.agent.llm import ModelReply, ToolCall
from regtrust.agent.runner import run_case
from regtrust.gapbench.schema import ReviewState


def _call(name: str, **args) -> ToolCall:
    return ToolCall(id=f"c-{name}-{len(json.dumps(args))}", name=name, input=args)


def _reply(*calls: ToolCall, text: str = "") -> ModelReply:
    stop = "tool_use" if calls else "end_turn"
    return ModelReply(
        provider="fake", model="fake-1", stop_reason=stop, text=text, tool_calls=list(calls)
    )


CLAUSE_QUOTES = {
    "1.1": "Model Risk keeps",
    "1.2": "Every AI model",
    "2.2": "Deployed AI is monitored",
}


def _finding(req, para, item, status, clauses):
    reg_quote = " ".join(PARAS[para].split()[:4])
    return _call(
        "record_finding",
        requirement_id=req,
        status=status,
        regulation_citations=[{"ref": f"{REG}:{para}", "item": item, "quote": reg_quote}],
        policy_citations=[{"ref": f"toy-policy:{c}", "quote": CLAUSE_QUOTES[c]} for c in clauses],
        reason="Checked the clause against the duty in the paragraph.",
        purpose="record the finding",
    )


def _correct_script() -> list[ModelReply]:
    """What a good model would do on toy-full: read, then record the right status."""
    script = [_reply(_call("read_register", purpose="get the requirements"))]
    for req, para, item, _, status, expected, _, _ in ROWS:
        reads = [_call("read_regulation_paragraph", para_id=f"{REG}:{para}", purpose="read rule")]
        reads += [
            _call("read_policy_section", ref=f"toy-policy:{c}", purpose="read clause")
            for c in expected
        ]
        script.append(_reply(*reads))  # several tool calls in one reply
        script.append(_reply(_finding(req, para, item, status, expected)))
    script.append(_reply(text="All 4 requirements recorded."))
    return script


@pytest.fixture
def fake_model(monkeypatch):
    """Install a fake provider. Returns the list of requests it received."""
    script: list[ModelReply] = []
    seen: list[dict] = []

    def fake(config, system, tools, history):
        seen.append({"system": system, "history": [dict(m) for m in history]})
        return script.pop(0) if script else _reply(text="done")

    monkeypatch.setitem(llm.PROVIDERS, "fake", fake)
    return script, seen


CONFIG = AgentConfig(provider="fake", model="fake-1")


def test_loop_runs_a_full_review_and_passes_with_good_answers(bench: Path, store, fake_model):
    script, seen = fake_model
    script.extend(_correct_script())
    result = run_case("toy-full", core.run_agent, store=store, config=CONFIG, bench_root=bench)
    assert result.report.passed, [m for m in result.report.metrics if not m.passed]
    assert result.run.prompt_version == prompts.PROMPT_VERSION
    assert all(f.review is ReviewState.PENDING for f in result.run.findings)
    # The first request holds the system prompt and the task message.
    assert seen[0]["system"] == prompts.SYSTEM_PROMPT
    assert "toy-full" in seen[0]["history"][0]["text"]
    # Every model call is logged, with the version the provider reported.
    assert result.run.model_version == "fake-1"
    assert sum(s.step == "model-call" for s in result.run.steps) == len(seen)


def test_tool_results_go_back_in_order_and_documents_are_wrapped(bench, store, fake_model):
    script, seen = fake_model
    script.extend(_correct_script())
    run_case("toy-full", core.run_agent, store=store, config=CONFIG, bench_root=bench)
    # Request 3 follows the reply that asked for several reads at once.
    results = seen[2]["history"][-1]
    assert results["role"] == "tool_results"
    names = [r["call"].name for r in results["results"]]
    assert names == ["read_regulation_paragraph", "read_policy_section"]
    assert all(r["content"].startswith("<document_text") for r in results["results"])


def test_model_that_stops_early_is_told_what_is_missing(bench, store, fake_model):
    script, seen = fake_model
    full = _correct_script()
    # Do only the first requirement, then claim to be done.
    script.extend(full[:3] + [_reply(text="Done.")] + full[3:])
    result = run_case("toy-full", core.run_agent, store=store, config=CONFIG, bench_root=bench)
    nudge = seen[4]["history"][-1]
    assert nudge["role"] == "user" and "toy-reg:1.2" in nudge["text"]
    assert any(s.step == "nudge" for s in result.run.steps)
    assert len(result.run.findings) == len(ROWS)


def test_nudges_are_limited(bench, store, fake_model):
    script, seen = fake_model
    script.extend([_reply(text="Done.")] * 5)
    result = run_case("toy-full", core.run_agent, store=store, config=CONFIG, bench_root=bench)
    assert len(seen) == 1 + core.MAX_COMPLETENESS_NUDGES
    assert result.run.steps[-1].step == "stop"


@pytest.mark.parametrize("stop", ["max_tokens", "refusal", "other"])
def test_loop_stops_and_logs_on_anything_but_tool_use_or_end_turn(bench, store, fake_model, stop):
    script, seen = fake_model
    script.append(ModelReply(provider="fake", model="fake-1", stop_reason=stop, stop_detail="x"))
    result = run_case("toy-full", core.run_agent, store=store, config=CONFIG, bench_root=bench)
    assert len(seen) == 1
    assert result.run.steps[-1].step == "stop" and stop in result.run.steps[-1].reason


def test_turn_limit_stops_the_loop(bench, store, fake_model):
    script, seen = fake_model
    script.extend([_reply(_call("read_register", purpose="again"))] * 10)
    config = AgentConfig(provider="fake", model="fake-1", max_turns=3)
    result = run_case("toy-full", core.run_agent, store=store, config=config, bench_root=bench)
    assert len(seen) == 3
    assert "turn limit" in result.run.steps[-1].reason


def test_unknown_provider_is_an_error(bench, store):
    config = AgentConfig(provider="nobody", model="x")
    with pytest.raises(ValueError, match="unknown provider"):
        run_case("toy-full", core.run_agent, store=store, config=config, bench_root=bench)


def test_task_message_has_case_facts_and_no_answer_key():
    brief = {
        "case_id": "c1",
        "mode": "full-review",
        "policy_id": "p",
        "policy_title": "T",
        "policy_version": "v1",
        "regulation": "r",
        "default_regulation_version": "2026",
        "regulation_versions": ["2026"],
        "obligations": 7,
        "changes": 0,
    }
    msg = prompts.build_task_message(brief)
    assert "c1" in msg and "7 requirements" in msg
    assert "covered" not in msg.lower()  # the task gives facts, never expected statuses


def test_env_file_is_gitignored():
    ignored = (Path(__file__).parents[1] / ".gitignore").read_text().splitlines()
    assert ".env" in ignored


# ---- provider adapters, with the real SDK types but a fake client (no network) -------------


def test_gemini_adapter_translates_both_ways(monkeypatch):
    genai = pytest.importorskip("google.genai")
    from google.genai import types

    sent = []

    class FakeModels:
        def generate_content(self, model, contents, config):
            sent.append((model, contents, config))
            part = types.Part(
                function_call=types.FunctionCall(name="read_register", args={"purpose": "p"}),
                thought_signature=b"\x00\xffsig",
            )
            return types.GenerateContentResponse(
                model_version="gemini-test-001",
                candidates=[
                    types.Candidate(
                        content=types.Content(role="model", parts=[part]),
                        finish_reason=types.FinishReason.STOP,
                    )
                ],
            )

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)
    config = AgentConfig(provider="gemini", model="gemini-test")
    tools = [{"name": "read_register", "description": "d", "input_schema": {"type": "object"}}]
    history = [{"role": "user", "text": "start"}]

    reply = llm.call_model(config, "sys", tools, history)
    assert reply.stop_reason == "tool_use" and reply.model == "gemini-test-001"
    (call,) = reply.tool_calls
    assert call.name == "read_register" and call.id
    json.dumps(reply.raw)  # the transcript can store it, bytes and all

    history += [
        {"role": "assistant", "text": "", "tool_calls": [call], "native": reply.native},
        {"role": "tool_results", "results": [{"call": call, "content": "{}", "is_error": False}]},
    ]
    llm.call_model(config, "sys", tools, history)
    contents = sent[1][1]
    assert contents[1] is reply.native  # sent back unchanged, signature included
    fr = contents[2].parts[0].function_response
    assert fr.name == "read_register" and fr.id == call.id and fr.response == {"output": "{}"}
    assert sent[1][2].automatic_function_calling.disable is True


def test_anthropic_adapter_translates_both_ways(monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    from anthropic.types import Message, TextBlock, ToolUseBlock, Usage

    sent = []

    class FakeMessages:
        def create(self, **kwargs):
            sent.append(kwargs)
            return Message(
                id="m1",
                type="message",
                role="assistant",
                model="claude-test-001",
                content=[
                    TextBlock(type="text", text="Reading."),
                    ToolUseBlock(type="tool_use", id="tu1", name="read_register", input={}),
                ],
                stop_reason="tool_use",
                usage=Usage(input_tokens=10, output_tokens=5),
            )

    class FakeClient:
        def __init__(self, **kwargs):
            self.messages = FakeMessages()

    monkeypatch.setattr(anthropic, "Anthropic", FakeClient)
    config = AgentConfig(provider="anthropic", model="claude-test", effort="high")
    history = [{"role": "user", "text": "start"}]
    reply = llm.call_model(config, "sys", [], history)
    assert reply.stop_reason == "tool_use" and reply.text == "Reading."
    assert reply.tool_calls[0].id == "tu1"

    history += [
        {"role": "assistant", "text": "", "tool_calls": reply.tool_calls, "native": reply.native},
        {
            "role": "tool_results",
            "results": [{"call": reply.tool_calls[0], "content": "bad", "is_error": True}],
        },
    ]
    llm.call_model(config, "sys", [], history)
    msgs = sent[1]["messages"]
    assert msgs[1] == {"role": "assistant", "content": reply.native}
    assert msgs[2]["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "tu1",
        "content": "bad",
        "is_error": True,
    }
    assert sent[1]["output_config"] == {"effort": "high"}
