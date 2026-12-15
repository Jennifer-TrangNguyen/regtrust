"""Layer 1 agent: the plumbing (tools, step log, runner) and the agent core.

The two halves (governance log G-033; since G-057 Claude writes both, and Trang owns and
reviews the core):

    plumbing                           the agent core
    -------------------------------   ---------------------------------
    workspace.py  what the agent sees  prompts.py     system prompt and task message
    tools.py      read-only tools      core.py        the tool loop
    recorder.py   step log, run file   guardrails.py  checks around every tool call
    runner.py     run a case, score it llm.py         the one door to Gemini or Claude
    config.py     model pin, kill switch
    demo_core.py  a no-AI stand-in core

Start with docs/guides/agent-core-guide.md.
"""
