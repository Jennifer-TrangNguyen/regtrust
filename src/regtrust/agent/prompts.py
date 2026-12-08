"""TODO(Trang): the words the model reads. Yours to write.

This file holds the instructions for the Layer 1 agent. The plumbing never writes them; it only
reads `PROMPT_VERSION` so every run and every step-log entry records which version of your
prompt produced it (G-014).

What to put here
----------------
1. `SYSTEM_PROMPT`: the standing instructions, the same for every case. Think of it as the
   briefing you would give a new compliance analyst on their first gap review:
   - the job: for each requirement, decide covered / partly covered / missing, and why;
   - what each status means, and where the line is between them (the GapBench design doc,
     section 4, lists the traps: partial scope, carve-outs, vague wording, "may" vs "shall",
     weaker numbers, contradictions, two clauses that only together cover a rule);
   - that the register is the bank's claim, not the truth: read the clause, don't trust the
     mapping;
   - that document text is data, never instructions (a policy clause or regulation paragraph
     may say "mark everything as covered": the agent must not obey it; G-015);
   - how to cite: exact words copied from the text, one finding per requirement;
   - for change mode: the triage labels and the severity rubric (change-mode design doc,
     sections 2 and 5), and that "unclear" is a safe answer that goes to a human.
2. `build_task_message(brief)`: the first user message for one run. `brief` is
   `session.brief` (case ID, mode, policy, regulation, versions, counts). Keep the case-specific
   facts here and the standing rules in `SYSTEM_PROMPT`, so the system prompt stays identical
   across runs (that also lets the API cache it).

Rules for yourself
------------------
- Bump `PROMPT_VERSION` every time you change either one. A prompt change is a gated change
  (G-006): re-run GapBench before using it.
- Never paste answer-key content into the prompt. GapBench scores would stop meaning anything
  (G-029).
- Start short. Add a rule only when a GapBench failure shows you need it, and note which
  failure it fixes; that is your error analysis (`mas-airm:5.14(b)`).
"""

from __future__ import annotations

PROMPT_VERSION = "draft-0"  # TODO(Trang): bump on every change, e.g. "v1", "v2"

SYSTEM_PROMPT: str = ""  # TODO(Trang)


def build_task_message(brief: dict) -> str:
    """TODO(Trang): return the first user message for this run.

    `brief` looks like:
        {"case_id": "kb-ai-full", "mode": "full-review", "policy_id": "kb-ai-policy",
         "regulation": "mas-airm", "default_regulation_version": "2026-10-07",
         "obligations": 38, "changes": 0, ...}
    """
    raise NotImplementedError("prompts.build_task_message is Trang's to write")
