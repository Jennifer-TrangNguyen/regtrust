"""A stand-in core with no AI in it: it shows the plumbing working end to end.

It does what a careless analyst would do: trust the register. Every obligation is recorded as
"covered" by the clause the register maps to it, without reading whether the clause really
meets the rule. In change mode it labels every change "unclear" and stops there.

It is expected to FAIL GapBench, on the hard rules. That is the point: it proves the runner,
tools, step log and harness fit together, and gives Trang's core a score to beat.

    uv run regtrust agent run kb-ai-full --core demo

It calls the tools exactly the way a model would, with a dict of inputs, so it is also a worked
example of `session.tools.call(...)`.
"""

from __future__ import annotations

import json

from .runner import AgentSession


def run_demo(session: AgentSession) -> None:
    tools = session.tools
    if session.brief["mode"] == "change":
        changes = json.loads(
            tools.call("read_change_items", {"purpose": "list the changes to triage"}).content
        )["changes"]
        for c in changes:
            if c["labelled_by_code"]:
                continue
            tools.call(
                "record_change_item",
                {
                    "change_id": c["change_id"],
                    "triage_label": "unclear",
                    "triage_reason": "Demo core: not read; sent to a human as unclear.",
                    "purpose": "demo: label every change unclear",
                },
            )
        return

    register = json.loads(
        tools.call("read_register", {"purpose": "get the list of obligations"}).content
    )
    for ob in register["obligations"]:
        tools.call(
            "read_regulation_paragraph",
            {"para_id": ob["para_id"], "purpose": f"read the rule behind {ob['req_id']}"},
        )
        policy_cites = []
        for ref in ob["mapped_clauses"]:
            result = tools.call(
                "read_policy_section", {"ref": ref, "purpose": "read mapped clause"}
            )
            if result.is_error:
                continue
            text = json.loads(result.content)["clauses"][0]["text"]
            policy_cites.append({"ref": ref, "quote": " ".join(text.split()[:6])})
        tools.call(
            "record_finding",
            {
                "requirement_id": ob["req_id"],
                "status": "covered" if policy_cites else "missing",
                "regulation_citations": [
                    {"ref": ob["para_id"], "item": ob["item"], "quote": ob["quote"]}
                ],
                "policy_citations": policy_cites,
                "reason": "Demo core: trusted the register's mapping without checking it.",
                "purpose": "demo: record what the register claims",
            },
        )
