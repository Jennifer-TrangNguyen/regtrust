"""The one place that talks to a model provider (Gemini or Claude).

Why this file exists
--------------------
Every AI company has its own API with its own message format. If `core.py` spoke Gemini's
format directly, switching to Claude later would mean rewriting the loop. So the loop speaks a
small, neutral format of our own, and this file translates it to and from each provider. To
swap provider you change one line in `agent.toml`; `core.py` does not change (G-057).

The neutral conversation ("history") is a plain list of dicts, oldest first:

    {"role": "user", "text": "Review policy kb-ai-policy ..."}
    {"role": "assistant", "text": "...", "tool_calls": [ToolCall, ...], "native": <provider data>}
    {"role": "tool_results", "results": [{"call": ToolCall, "content": "...", "is_error": False}]}

`native` keeps the provider's own copy of the model's reply. Both providers require their
reply to be sent back unchanged on the next call: Claude's hidden "thinking" blocks and Gemini's
"thought signatures" are checked by the API, so we never rebuild them ourselves.

The one function the core uses is `call_model(...)`. It returns a `ModelReply`.

API keys are read from environment variables only (`GEMINI_API_KEY` or `ANTHROPIC_API_KEY`),
which `load_dotenv()` fills from a `.env` file if you have one. `.env` is in `.gitignore`, so a
key is never committed. There is no other place a key can come from.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from pydantic import BaseModel, Field

from .config import AgentConfig

# ---- the neutral shapes ---------------------------------------------------------------------


class ToolCall(BaseModel):
    """One request from the model to run one tool."""

    id: str  # matches the call to its result
    name: str  # e.g. "read_policy_section"
    input: dict  # the arguments the model chose, e.g. {"ref": "kb-ai-policy:7.3", ...}


class ModelReply(BaseModel):
    """What came back from one model call, in our neutral format.

    The recorder reads `.model` and `.stop_reason` from it and saves all of it (except the
    fields marked `exclude`) to the transcript, so every reply is on file (`mas-airm:5.23(d)`).
    """

    provider: str
    model: str | None  # the exact model version the API says it used
    stop_reason: str  # "tool_use" | "end_turn" | "max_tokens" | "refusal" | "other"
    stop_detail: str = ""  # the provider's own words for why it stopped
    text: str = ""  # any plain words the model wrote
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: dict = Field(default_factory=dict)  # token counts, for cost tracking
    raw: dict = Field(default_factory=dict)  # the provider's full reply, as plain JSON
    native: Any = Field(default=None, exclude=True)  # sent back unchanged next turn
    log_request: dict = Field(default_factory=dict, exclude=True)  # what we sent, for the log


# ---- the one function the core calls --------------------------------------------------------


def call_model(config: AgentConfig, system: str, tools: list[dict], history: list[dict]):
    """Send the conversation so far to the provider named in agent.toml; return a ModelReply.

    No retry loop here: each SDK retries temporary failures (including "too many requests"
    on the free tier) by itself. A final failure raises, so a broken run is visible.
    """
    provider = PROVIDERS.get(config.provider)
    if provider is None:
        raise ValueError(
            f"unknown provider {config.provider!r} in agent.toml; use {list(PROVIDERS)}"
        )
    reply = provider(config, system, tools, history)
    # What we log as "the request": settings, system prompt, tools and the neutral history.
    reply.log_request = {
        "provider": config.provider,
        "model": config.model,
        "max_tokens": config.max_tokens,
        "effort": config.effort,
        "system": system,
        "tools": tools,
        "messages": [_for_log(m) for m in history],
    }
    return reply


def load_dotenv() -> None:
    """Copy keys from a `.env` file (if there is one) into the environment. Never overwrites
    a variable that is already set."""
    try:
        from dotenv import load_dotenv as _load
    except ImportError:  # python-dotenv is in the "agent" extra; without it, use plain env vars
        return
    _load(override=False)


# ---- Gemini (google-genai SDK) --------------------------------------------------------------


def _call_gemini(config: AgentConfig, system: str, tools: list[dict], history: list[dict]):
    from google import genai
    from google.genai import types

    load_dotenv()
    # The client reads GEMINI_API_KEY from the environment. The retry options make the SDK wait
    # and try again on "429 too many requests", which the free tier returns often.
    client = genai.Client(
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=6, initial_delay=10, max_delay=90)
        )
    )

    # 1. Our history -> Gemini "contents". Gemini calls the model's role "model".
    contents = []
    for m in history:
        if m["role"] == "user":
            contents.append(types.Content(role="user", parts=[types.Part(text=m["text"])]))
        elif m["role"] == "assistant":
            contents.append(m["native"])  # unchanged, thought signatures and all
        else:  # tool_results: one function_response part per tool call, in the same order
            parts = []
            for r in m["results"]:
                key = "error" if r["is_error"] else "output"
                parts.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=r["call"].id, name=r["call"].name, response={key: r["content"]}
                        )
                    )
                )
            contents.append(types.Content(role="user", parts=parts))

    # 2. Our tool specs -> Gemini function declarations (they accept the same JSON Schema).
    declarations = [
        types.FunctionDeclaration(
            name=t["name"], description=t["description"], parameters_json_schema=t["input_schema"]
        )
        for t in tools
    ]
    settings = types.GenerateContentConfig(
        system_instruction=system,
        tools=[types.Tool(function_declarations=declarations)],
        max_output_tokens=config.max_tokens,
        # Our loop runs the tools, so the SDK must not run any by itself.
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    # 3. The call itself.
    response = client.models.generate_content(
        model=config.model, contents=contents, config=settings
    )

    # 4. Gemini's reply -> our ModelReply.
    raw = _to_json(response)
    if not response.candidates:  # the prompt itself was blocked
        reason = str(getattr(response.prompt_feedback, "block_reason", "") or "no candidates")
        return ModelReply(
            provider="gemini",
            model=response.model_version,
            stop_reason="refusal",
            stop_detail=reason,
            raw=raw,
            native=types.Content(role="model", parts=[types.Part(text="")]),
        )
    candidate = response.candidates[0]
    native = candidate.content or types.Content(role="model", parts=[])
    text, calls = "", []
    for part in native.parts or []:
        if part.function_call:
            # Gemini may leave the id empty; we make one so each result finds its call.
            call_id = part.function_call.id or f"call-{uuid.uuid4().hex[:8]}"
            part.function_call.id = call_id
            calls.append(
                ToolCall(
                    id=call_id, name=part.function_call.name, input=part.function_call.args or {}
                )
            )
        elif part.text and not part.thought:
            text += part.text
    finish = str(candidate.finish_reason.value if candidate.finish_reason else "")
    if calls:
        stop = "tool_use"
    elif finish == "STOP":
        stop = "end_turn"
    elif finish == "MAX_TOKENS":
        stop = "max_tokens"
    elif finish in {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}:
        stop = "refusal"
    else:
        stop = "other"
    usage = response.usage_metadata
    return ModelReply(
        provider="gemini",
        model=response.model_version,
        stop_reason=stop,
        stop_detail=finish,
        text=text,
        tool_calls=calls,
        usage={
            "input_tokens": getattr(usage, "prompt_token_count", None),
            "output_tokens": getattr(usage, "candidates_token_count", None),
            "thinking_tokens": getattr(usage, "thoughts_token_count", None),
        },
        raw=raw,
        native=native,
    )


# ---- Claude (anthropic SDK) -----------------------------------------------------------------


def _call_anthropic(config: AgentConfig, system: str, tools: list[dict], history: list[dict]):
    import anthropic

    load_dotenv()
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY; retries temporary errors itself

    # 1. Our history -> Claude "messages". Tool results go back in a "user" message.
    messages = []
    for m in history:
        if m["role"] == "user":
            messages.append({"role": "user", "content": m["text"]})
        elif m["role"] == "assistant":
            messages.append({"role": "assistant", "content": m["native"]})  # unchanged
        else:
            blocks = []
            for r in m["results"]:
                block = {
                    "type": "tool_result",
                    "tool_use_id": r["call"].id,
                    "content": r["content"],
                }
                if r["is_error"]:
                    block["is_error"] = True
                blocks.append(block)
            messages.append({"role": "user", "content": blocks})

    # 2. The call. Our tool specs are already in Claude's shape.
    response = client.messages.create(
        model=config.model,
        max_tokens=config.max_tokens,
        system=system,
        tools=tools,
        messages=messages,
        output_config={"effort": config.effort},
    )

    # 3. Claude's reply -> our ModelReply.
    text, calls = "", []
    for block in response.content:
        if block.type == "text":
            text += block.text
        elif block.type == "tool_use":
            calls.append(ToolCall(id=block.id, name=block.name, input=block.input))
    known = {"tool_use", "end_turn", "max_tokens", "refusal"}
    stop = response.stop_reason if response.stop_reason in known else "other"
    return ModelReply(
        provider="anthropic",
        model=response.model,
        stop_reason=stop,
        stop_detail=str(response.stop_reason),
        text=text,
        tool_calls=calls,
        usage={
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
        raw=_to_json(response),
        native=response.content,
    )


# The provider table. Tests add a fake provider here so they need no API key and no network.
PROVIDERS = {"gemini": _call_gemini, "anthropic": _call_anthropic}


# ---- small helpers --------------------------------------------------------------------------


def _to_json(obj: Any) -> dict:
    """An SDK object as plain JSON data (bytes and dates become strings)."""
    data = obj.model_dump() if hasattr(obj, "model_dump") else obj
    return json.loads(json.dumps(data, default=str))


def _for_log(message: dict) -> dict:
    """A history entry without the provider's native copy (the reply is logged in full
    already, as `raw`, when it comes back)."""
    return {k: v for k, v in message.items() if k != "native"}
