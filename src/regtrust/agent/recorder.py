"""The run recorder: builds the `RunOutput` file and the step log as the agent works.

Everything the agent does goes through here, so the step log is complete by construction
(governance log G-014, G-035):

- every tool call becomes a `StepLogEntry` (the tools call `log_step` for you);
- every refused tool call is logged too, with no tool name, so a refusal never looks like use;
- every model call is kept in a transcript file next to the run file: what was sent, what came
  back, and the exact model version the API reports (`mas-airm:5.23(d)`).

The core (Trang's code) only needs `log_model_call` and, in guardrails, `log_refusal`.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..gapbench.schema import ChangeItem, Finding, ImpactLink, Mode, RunOutput, StepLogEntry


def _now() -> datetime:
    return datetime.now(UTC)


def _plain(obj: Any) -> Any:
    """Turn SDK objects (pydantic models) into plain JSON-able data for the transcript."""
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, list):
        return [_plain(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    return obj


class RunRecorder:
    def __init__(
        self,
        *,
        case_id: str,
        mode: Mode,
        model: str,
        prompt_version: str,
        rubric_version: str | None,
        trigger: str,
        run_id: str | None = None,
    ):
        started = _now()
        self.run_id = run_id or f"{case_id}:{started:%Y%m%dT%H%M%SZ}:{uuid.uuid4().hex[:6]}"
        self.mode = mode
        self.model = model
        self.model_version: str | None = None
        self.prompt_version = prompt_version
        self.rubric_version = rubric_version
        self.trigger = trigger
        self.started_at = started
        self.steps: list[StepLogEntry] = []
        self.findings: dict[str, Finding] = {}
        self.change_items: dict[str, ChangeItem] = {}
        self.impact_links: dict[tuple[str, str], ImpactLink] = {}
        self.transcript: list[dict] = []
        self._messages_logged = 0
        self._system_logged: Any = None
        self._tools_logged: Any = None

    # ---- step log ------------------------------------------------------------------------

    def log_step(
        self,
        step: str,
        *,
        tool: str | None = None,
        inputs: list[str] | None = None,
        outputs: list[str] | None = None,
        reason: str = "",
    ) -> str:
        sid = f"step-{len(self.steps) + 1:04d}"
        self.steps.append(
            StepLogEntry(
                step_id=sid,
                run_id=self.run_id,
                mode=self.mode,
                trigger=self.trigger,
                step=step,
                tool=tool,
                inputs=inputs or [],
                outputs=outputs or [],
                model=self.model,
                model_version=self.model_version,
                prompt_version=self.prompt_version,
                rubric_version=self.rubric_version,
                at=_now(),
                reason=reason,
            )
        )
        return sid

    def log_refusal(self, tool_name: str, reason: str) -> str:
        """A tool call that was blocked (by a guardrail, or because the tool does not exist).

        Logged with `tool=None`: the call never ran, so it must not count as tool use in the
        harness's read-only check. The attempted name is kept in the reason."""
        return self.log_step("refused", reason=f"refused call to {tool_name!r}: {reason}")

    # ---- model calls ---------------------------------------------------------------------

    def log_model_call(self, request: dict, response: Any) -> str:
        """Call once after every `client.messages.create(...)`.

        `request` is the keyword arguments you sent (model, system, tools, messages, ...).
        Only messages not logged before are stored, so the transcript does not repeat the whole
        conversation on every turn. The system prompt and tool list are stored when they change.
        """
        messages = request.get("messages", [])
        entry: dict[str, Any] = {
            "at": _now().isoformat(),
            "request": {
                k: _plain(v) for k, v in request.items() if k not in ("messages", "system", "tools")
            },
            "new_messages": _plain(messages[self._messages_logged :]),
            "response": _plain(response),
        }
        self._messages_logged = len(messages)
        if request.get("system") != self._system_logged:
            entry["system"] = self._system_logged = _plain(request.get("system"))
        if request.get("tools") != self._tools_logged:
            entry["tools"] = self._tools_logged = _plain(request.get("tools"))
        self.transcript.append(entry)

        version = getattr(response, "model", None)
        if version:
            self.model_version = str(version)
        stop = getattr(response, "stop_reason", None)
        return self.log_step(
            "model-call",
            reason=f"turn {len(self.transcript)}, stop_reason={stop}",
        )

    # ---- records (called by the record_* tools) -------------------------------------------

    def put_finding(self, f: Finding) -> None:
        self.findings[f.finding_id] = f

    def put_change_item(self, c: ChangeItem) -> None:
        self.change_items[c.change_id] = c

    def put_impact_link(self, link: ImpactLink) -> None:
        self.impact_links[(link.change_id, link.policy_clause.ref)] = link

    # ---- output --------------------------------------------------------------------------

    def finish(self, case_id: str) -> RunOutput:
        return RunOutput(
            run_id=self.run_id,
            case_id=case_id,
            mode=self.mode,
            model=self.model,
            model_version=self.model_version or "unknown (no model call logged)",
            prompt_version=self.prompt_version,
            rubric_version=self.rubric_version,
            started_at=self.started_at,
            findings=list(self.findings.values()),
            change_items=list(self.change_items.values()),
            impact_links=list(self.impact_links.values()),
            steps=self.steps,
        )

    def write(self, run: RunOutput, out_dir: Path) -> tuple[Path, Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = self.run_id.replace(":", "_")
        run_path = out_dir / f"{stem}.json"
        transcript_path = out_dir / f"{stem}.transcript.jsonl"
        run_path.write_text(run.model_dump_json(indent=2), encoding="utf-8")
        with transcript_path.open("w", encoding="utf-8") as fh:
            for entry in self.transcript:
                fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        return run_path, transcript_path
