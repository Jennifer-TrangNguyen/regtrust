"""Layer 1 agent: the plumbing (tools, step log, runner) and the agent core.

Who writes what (project rule, governance log G-032):

    plumbing, written by Claude       the agent core, written by Trang
    -------------------------------   ---------------------------------
    workspace.py  what the agent sees  prompts.py     system prompt and task message
    tools.py      read-only tools      core.py        the tool loop
    recorder.py   step log, run file   guardrails.py  checks around every tool call
    runner.py     run a case, score it
    config.py     model pin, kill switch
    demo_core.py  a no-AI stand-in core

Start with docs/guides/agent-core-guide.md.
"""
