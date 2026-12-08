"""TODO(Trang): the tool loop. Yours to write.

`run_agent(session)` is called once per run by the runner. When it returns, the runner saves
whatever was recorded and scores it, so the core does not write files or compute scores.

What you have in `session`
--------------------------
- `session.brief`: facts about the case, for your first message (see prompts.py).
- `session.tools.specs()`: the tool definitions, ready for `tools=` in the API request.
- `session.tools.call(name, input_dict)`: runs one tool; returns a `ToolResult` with
  `.content` (text), `.is_error`, and `.as_block(tool_use_id)` (the `tool_result` block to send
  back). It never raises for a bad call; it returns an error result the model can read.
- `session.recorder.log_model_call(request_kwargs, response)`: call after EVERY model call.
  This is the transcript `mas-airm:5.23(d)` asks for, and it records the model version.
- `session.config`: model ID, effort, max_tokens, max_turns from agent.toml (never hard-code
  the model: G-020).
- `session.notes`: a dict you may use for your own state (e.g. which IDs were read).

What the loop must do (in plain words; the guide walks through each)
--------------------------------------------------------------------
1. Make an `anthropic.Anthropic()` client and the first message list:
   one user message from `prompts.build_task_message(session.brief)`.
2. Repeat, one model call per turn:
   a. ask `guardrails.should_stop(turn, session)`; stop if it says so;
   b. call the API with the model, system prompt, tools, messages, max_tokens and effort from
      config, then `session.recorder.log_model_call(...)`;
   c. add the model's reply to the messages, unchanged (the whole `response.content`);
   d. look at `response.stop_reason`:
      - "tool_use": for EACH `tool_use` block: guardrail check, then `session.tools.call`,
        then `guardrails.present_tool_result`. Send ALL the results back together in ONE user
        message, in the same order;
      - "end_turn": the model says it is done. Stop;
      - "max_tokens": the reply was cut off. Decide: stop, or ask it to continue;
      - "refusal": the model declined. Log it and stop;
      - anything else: log it and stop. Never loop forever on something unexpected.
3. Return. Do not catch every exception silently: a crash should be visible.

What it must NOT do
-------------------
- Read files, call other services, or import from `regtrust.gapbench.cases` (the answer key
  lives there).
- Approve findings or change their review state. Only a person does that (G-013).
- Retry API errors in a loop of your own; the SDK already retries (`max_retries`).

Run it with:  uv run regtrust agent run kb-ai-full        (needs `uv sync --extra agent`
and Claude API credentials: `ant auth login`, or set ANTHROPIC_API_KEY).
"""

from __future__ import annotations

from .runner import AgentSession


def run_agent(session: AgentSession) -> None:
    """TODO(Trang): the tool loop described above."""
    raise NotImplementedError(
        "core.run_agent is Trang's to write. Until then, try: regtrust agent run <case> --core demo"
    )
