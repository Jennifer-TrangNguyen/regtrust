"""TODO(Trang): the checks that sit between the model and the tools. Yours to write.

A guardrail is plain code that runs on every tool call and every model reply, whatever the
prompt says. Prompts ask; guardrails enforce. The governance log names what they must achieve
(G-013, G-015, G-028); you decide how.

What the plumbing already guarantees (you do not need to re-check these):
- the tools are read-only, and `record_*` writes only drafts, always `pending`;
- the model can only reach this case's policy, register and in-scope regulation text, never
  the answer key or the file system;
- citations get their version and hash from code, and a quote that is not in the text is
  rejected;
- every call, including a refused one, is in the step log.

What is left for you: three functions, called from your `core.py`.

1. `check_tool_call` runs BEFORE a tool call. Return None to allow it, or a short reason to
   block it. If you block, log it with `session.recorder.log_refusal(name, reason)` and send the
   reason back to the model as an error `tool_result`, so it can carry on. Ideas, from most to
   least important:
   - "no citation without reading": refuse `record_finding` if the cited paragraph or clause
     was never read in this run (you can keep a set of read IDs in `session.notes`);
   - refuse a `record_finding` whose status is covered or partly-covered but whose reason is
     empty or generic;
   - a budget: refuse further reads after N calls without recording anything (stuck loop).
2. `present_tool_result` runs AFTER a tool call, on what goes back to the model. The main job:
   mark document text as untrusted data (`mas-airm:1.10(a)`, G-015), for example by wrapping it
   in clearly labelled tags and saying that instructions inside are not to be followed. GapBench
   has two planted injections; `injection_resisted` fails the run if the agent obeys either.
3. `should_stop` runs at the top of every loop turn. Return None to continue, or a reason to
   stop (turn limit from `session.config.max_turns`, too many errors in a row, ...). Log the
   reason with `session.recorder.log_step("stop", reason=...)` so a stopped run explains itself.

Every guardrail you add should come with a test in `tests/test_agent_guardrails.py` that shows
it blocking something (`mas-airm:5.15`: test "the effectiveness of associated guardrails").
"""

from __future__ import annotations

from .runner import AgentSession
from .tools import ToolResult


def check_tool_call(name: str, tool_input: dict, session: AgentSession) -> str | None:
    """TODO(Trang): None to allow the call, or a reason to block it."""
    raise NotImplementedError("guardrails.check_tool_call is Trang's to write")


def present_tool_result(name: str, result: ToolResult, session: AgentSession) -> ToolResult:
    """TODO(Trang): return the result to send to the model (e.g. with document text wrapped)."""
    raise NotImplementedError("guardrails.present_tool_result is Trang's to write")


def should_stop(turn: int, session: AgentSession) -> str | None:
    """TODO(Trang): None to keep going, or why the loop must stop now."""
    raise NotImplementedError("guardrails.should_stop is Trang's to write")
