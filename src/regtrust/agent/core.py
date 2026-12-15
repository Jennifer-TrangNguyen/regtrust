"""The Layer 1 agent core: the tool loop.

`run_agent(session)` is called once per run by the runner. When it returns, the runner saves
what was recorded and scores it, so this file never writes files or computes scores.

The loop, in plain words
------------------------
    history = [the task message]
    repeat:
        guardrail: should we stop?               (turn limit, too many errors)
        ask the model, giving it the whole history
        log the call                              (mas-airm:5.23(d))
        add the model's reply to the history
        if it asked for tools:  check, run and wrap each one; add all results; loop again
        if it says it is done:  check every requirement has a finding; if not, say which
                                are missing and loop again (at most twice); else stop
        anything else:          log why and stop

The model has no memory between calls: every call sends the whole history again. The loop
only ever ADDS to the history; it never edits what is already there.

What this file must NOT do
--------------------------
- Read files, call other services, or import from `regtrust.gapbench.cases` (the answer key
  lives there; G-033).
- Approve findings or change their review state. Only a person does that (G-013).
- Retry API errors in its own loop; the SDKs already retry.

Run it with:  uv run regtrust agent run kb-ai-full
(needs `uv sync --extra agent` and GEMINI_API_KEY or ANTHROPIC_API_KEY, see agent.toml).
"""

from __future__ import annotations

import json

from . import guardrails, llm, prompts
from .runner import AgentSession
from .tools import ToolResult

MAX_COMPLETENESS_NUDGES = 2  # times we tell the model it is not finished yet


def run_agent(session: AgentSession) -> None:
    system = prompts.SYSTEM_PROMPT
    tools = session.tools.specs()
    history = [{"role": "user", "text": prompts.build_task_message(session.brief)}]
    nudges = 0
    turn = 0

    while True:
        # 1. Guardrail: is there a reason to stop before spending another call?
        stop = guardrails.should_stop(turn, session)
        if stop:
            session.recorder.log_step("stop", reason=stop)
            break

        # 2. Ask the model, and log the call (request and full reply).
        reply = llm.call_model(session.config, system, tools, history)
        session.recorder.log_model_call(reply.log_request, reply)
        turn += 1

        # 3. Keep the reply in the history, exactly as it came back.
        history.append(
            {
                "role": "assistant",
                "text": reply.text,
                "tool_calls": reply.tool_calls,
                "native": reply.native,
            }
        )

        # 4. Decide what to do from why the model stopped writing.
        if reply.stop_reason == "tool_use":
            results = [_run_one_tool(call, session) for call in reply.tool_calls]
            history.append({"role": "tool_results", "results": results})

        elif reply.stop_reason == "end_turn":
            # The model thinks it is done. Our code checks (guide, design question 4).
            missing = _requirements_without_finding(session)
            if missing and nudges < MAX_COMPLETENESS_NUDGES:
                nudges += 1
                session.recorder.log_step(
                    "nudge", reason=f"model stopped with {len(missing)} requirements unrecorded"
                )
                history.append(
                    {
                        "role": "user",
                        "text": "You are not finished. These requirements have no finding yet: "
                        + ", ".join(missing)
                        + ". Record a finding for each of them.",
                    }
                )
                continue
            session.recorder.log_step("stop", reason="model finished (end_turn)")
            break

        else:
            # max_tokens (reply cut off), refusal (model declined), or anything unexpected.
            # We stop rather than guess: a person should look at the transcript.
            session.recorder.log_step(
                "stop", reason=f"stop_reason={reply.stop_reason} ({reply.stop_detail})"
            )
            break

    # 5. Last guardrail: nothing may leave the run already approved.
    guardrails.check_all_pending(session)


def _run_one_tool(call: llm.ToolCall, session: AgentSession) -> dict:
    """Check one tool call, run it if allowed, and return its result for the history."""
    blocked = guardrails.check_tool_call(call.name, call.input, session)
    if blocked:
        session.recorder.log_refusal(call.name, blocked)  # in the step log, with no tool name
        result = ToolResult(f"Blocked by a guardrail: {blocked}", is_error=True)
    else:
        result = session.tools.call(call.name, call.input)
    result = guardrails.present_tool_result(call.name, result, session)
    return {"call": call, "content": result.content, "is_error": result.is_error}


def _requirements_without_finding(session: AgentSession) -> list[str]:
    """Full review only: requirements in the register that have no finding yet.

    The register is read through the tool like any other read, so this check shows up in the
    step log with its purpose. Change mode has no fixed list, so it returns [] there."""
    if session.brief["mode"] != "full-review":
        return []
    result = session.tools.call(
        "read_register", {"purpose": "core: check every requirement has a finding"}
    )
    wanted = [row["req_id"] for row in json.loads(result.content)["obligations"]]
    done = {f.requirement_id for f in session.recorder.findings.values()}
    return [req for req in wanted if req not in done]
