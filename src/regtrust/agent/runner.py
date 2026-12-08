"""Run an agent core on a GapBench case, save the run, and score it.

    case files --> Workspace (no answer key) --> ToolBox + RunRecorder --> core(session)
                                                                            |
    score report <-- GapBench harness <-- run.json + transcript.jsonl <-----+

The runner does the parts that are plain code and the same for every core:

1. refuse to start if the mode is switched off in `agent.toml` (kill switch, G-016);
2. load the case and build the agent's `Workspace`, which leaves the answer key out (G-032);
3. label pure renumberings by code, before the agent starts (design doc step 3a, G-005);
4. hand the core an `AgentSession` and let it work;
5. write the run file and the model transcript, then score the run with the harness.

The core is any function `core(session) -> None`. Trang's is `regtrust.agent.core:run_agent`.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..gapbench.cases import DEFAULT_ROOT, Prepared, load_case, prepare
from ..gapbench.ranking import RUBRIC_VERSION
from ..gapbench.schema import ChangeItem, RunOutput, TriageLabel
from ..gapbench.score import Report, load_thresholds, score
from ..pipeline.store import Store
from .config import AgentConfig
from .recorder import RunRecorder
from .tools import ToolBox, _auto_cite
from .workspace import Workspace


class ModeDisabled(RuntimeError):
    pass


@dataclass
class AgentSession:
    """Everything a core gets. It has no way to reach the answer key or the file system."""

    brief: dict
    tools: ToolBox
    recorder: RunRecorder
    config: AgentConfig
    notes: dict = field(default_factory=dict)  # free space for the core, e.g. turn counts


Core = Callable[[AgentSession], None]


@dataclass
class RunResult:
    run: RunOutput
    report: Report
    run_path: Path | None
    transcript_path: Path | None


def load_core(spec: str) -> Core:
    """`'demo'`, or `'package.module:function'`."""
    if spec == "demo":
        spec = "regtrust.agent.demo_core:run_demo"
    module, _, name = spec.partition(":")
    return getattr(importlib.import_module(module), name or "run_agent")


def current_prompt_version() -> str:
    try:
        from . import prompts

        return str(prompts.PROMPT_VERSION)
    except Exception:  # noqa: BLE001 - an unfinished prompts.py must not stop a demo run
        return "unset"


def code_triage(ws: Workspace, rec: RunRecorder) -> None:
    """Step 3a: identical text under a new number is labelled `renumbering` by code."""
    for c in ws.changes:
        if not c.is_pure_renumbering:
            continue
        sid = rec.log_step(
            "triage-code",
            inputs=[c.old.para_id, c.new.para_id],  # type: ignore[union-attr]
            outputs=[c.change_id],
            reason="identical text under a new number",
        )
        rec.put_change_item(
            ChangeItem(
                change_id=c.change_id,
                kind=c.kind.value,
                old_cite=_auto_cite(c.old),  # type: ignore[arg-type]
                new_cite=_auto_cite(c.new),  # type: ignore[arg-type]
                triage_label=TriageLabel.RENUMBERING,
                triage_by="code",
                triage_reason="Text identical (same hash); number changed.",
                step_id=sid,
            )
        )


def open_session(
    case_id: str,
    *,
    store: Store,
    config: AgentConfig,
    bench_root: Path = DEFAULT_ROOT,
    trigger: str = "gapbench",
    prompt_version: str | None = None,
) -> tuple[AgentSession, Prepared]:
    """Set up one run without starting a core. Handy for experiments in a notebook or script:

        session, _ = open_session("kb-ai-full", store=store, config=load_config())
        print(session.tools.call("read_register", {"purpose": "look around"}).content)

    The second value holds the answer key. Pass it to the harness only; never to the core.
    """
    loaded = load_case(case_id, bench_root)
    if not config.mode_enabled(loaded.case.mode):
        raise ModeDisabled(
            f"{loaded.case.mode} is switched off in agent.toml [kill_switch]. "
            "Manual fallback: `regtrust diff --verbose`."
        )
    prepared = prepare(loaded, store)
    ws = Workspace.from_prepared(prepared)
    rec = RunRecorder(
        case_id=case_id,
        mode=ws.mode,
        model=config.model,
        prompt_version=prompt_version or current_prompt_version(),
        rubric_version=RUBRIC_VERSION,
        trigger=trigger,
    )
    code_triage(ws, rec)
    session = AgentSession(brief=ws.brief(), tools=ToolBox(ws, rec), recorder=rec, config=config)
    return session, prepared


def run_case(
    case_id: str,
    core: Core,
    *,
    store: Store,
    config: AgentConfig,
    bench_root: Path = DEFAULT_ROOT,
    out_dir: Path | None = None,
    trigger: str = "gapbench",
    prompt_version: str | None = None,
) -> RunResult:
    session, prepared = open_session(
        case_id,
        store=store,
        config=config,
        bench_root=bench_root,
        trigger=trigger,
        prompt_version=prompt_version,
    )
    rec = session.recorder
    try:
        core(session)
    finally:
        # Save whatever was recorded, even if the core crashed: a partial run is evidence too.
        run = rec.finish(case_id)
        paths = rec.write(run, out_dir) if out_dir else (None, None)

    report = score(run, prepared, load_thresholds(bench_root))
    return RunResult(run=run, report=report, run_path=paths[0], transcript_path=paths[1])
