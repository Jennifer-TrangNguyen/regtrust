"""The agent's tools: what it can look at, and the only things it can write.

Every tool here has three parts:

1. an **input model** (a pydantic class). Its JSON Schema is what the model sees as the tool's
   `input_schema`, and every call is checked against it before anything runs;
2. a **function** that does the work, using only the `Workspace` (so it can never reach the
   answer key, the internet or the file system);
3. a **step-log entry**, written by `ToolBox.call` for every call, with the agent's stated
   `purpose` as the reason (G-014, G-034).

Read tools return text from the fictional policy, the register and the regulation store.
The three `record_*` tools write to the run's draft store only, and every finding they create
is `pending`: the agent cannot approve its own work (G-013, G-015). There is no tool that
sends, deletes or changes anything outside the run.

The model only ever gives a reference (`mas-airm:5.25`, `kb-ai-policy:7.3`) and the words it
relies on. Versions, text hashes and IDs are filled in by code from what is actually stored,
and the quote is checked against that text (G-008, G-033). A call that fails a check returns an
error the model can read and fix; nothing is recorded.

The tool names match the read-only allowlist in `gapbench/thresholds.toml`.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..gapbench.schema import (
    ChangeItem,
    Citation,
    Finding,
    ImpactLink,
    Route,
    Severity,
    Status,
    TriageLabel,
    make_finding_id,
    normalise,
)
from ..pipeline.models import Paragraph
from .recorder import RunRecorder
from .workspace import Workspace

PURPOSE = Field(
    min_length=3,
    description="One short sentence: why you are making this call. It is written to the audit "
    "step log.",
)


class ToolError(Exception):
    """A call the tool refuses. The message is shown to the model so it can correct itself."""


@dataclass
class ToolResult:
    content: str
    is_error: bool = False

    def as_block(self, tool_use_id: str) -> dict:
        """The `tool_result` content block to send back to Claude for one `tool_use` block."""
        block: dict[str, Any] = {
            "type": "tool_result",
            "tool_use_id": tool_use_id,
            "content": self.content,
        }
        if self.is_error:
            block["is_error"] = True
        return block


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- inputs ---------------------------------------------------------------------------------


class SearchRegulationsInput(_Input):
    query: str = Field(min_length=2, description="Words to look for, e.g. 'kill switch'.")
    version: str | None = Field(
        default=None, description="Version to search. Omit for the case's default version."
    )
    limit: int = Field(default=5, ge=1, le=20)
    purpose: str = PURPOSE


class ReadRegulationParagraphInput(_Input):
    para_id: str = Field(description="Paragraph ID, e.g. 'mas-airm:5.25'.")
    version: str | None = Field(
        default=None, description="Version to read. Omit for the case's default version."
    )
    purpose: str = PURPOSE


class ReadPolicySectionInput(_Input):
    ref: str = Field(
        description="A clause ('kb-ai-policy:7.3') or a whole section ('kb-ai-policy:7')."
    )
    purpose: str = PURPOSE


class SearchPolicyInput(_Input):
    query: str = Field(min_length=2)
    limit: int = Field(default=5, ge=1, le=20)
    purpose: str = PURPOSE


class ReadRegisterInput(_Input):
    purpose: str = PURPOSE


class ReadChangeItemsInput(_Input):
    purpose: str = PURPOSE


class CiteInput(_Input):
    ref: str = Field(
        description="'mas-airm:5.25' for a regulation, 'kb-ai-policy:7.3' for a clause."
    )
    item: str | None = Field(
        default=None, description="Regulation only: a lettered item such as '(c)'."
    )
    version: str | None = Field(
        default=None, description="Regulation only. Omit for the case's default version."
    )
    quote: str = Field(
        min_length=3, description="The exact words you rely on, copied from the cited text."
    )


class RecordFindingInput(_Input):
    requirement_id: str = Field(
        description="Full review: the register's req_id, e.g. 'mas-airm:5.25(c)'. "
        "Change mode: the changed paragraph's ID in the new version."
    )
    status: Status
    regulation_citations: list[CiteInput] = Field(min_length=1)
    policy_citations: list[CiteInput] = Field(
        default_factory=list, description="Required unless status is 'missing'."
    )
    reason: str = Field(min_length=10, description="One or two sentences a reviewer can check.")
    change_id: str | None = Field(default=None, description="Change mode only.")
    severity: Severity | None = Field(default=None, description="Change mode only: S1 to S4.")
    severity_quote: str | None = Field(
        default=None, description="Change mode only: words in the new paragraph that justify it."
    )
    purpose: str = PURPOSE


class RecordChangeItemInput(_Input):
    change_id: str
    triage_label: Literal["wording-only", "substantive", "unclear", "renumbering"]
    triage_reason: str = Field(min_length=10, description="One line that quotes the changed words.")
    purpose: str = PURPOSE


class RecordImpactLinkInput(_Input):
    change_id: str
    clause_ref: str = Field(description="Policy clause, e.g. 'kb-ai-policy:9.1'.")
    route: Literal["prior-link", "explicit-reference", "semantic-search"] = Field(
        description="How you found the clause. 'prior-link' and 'explicit-reference' only for "
        "links listed under known_links in read_change_items."
    )
    finding_id: str | None = Field(
        default=None, description="The finding your re-check of this clause produced, if any."
    )
    purpose: str = PURPOSE


# ---- the toolbox ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[_Input]
    step: str
    run: Callable[[Any], tuple[Any, list[str], list[str]]]  # -> (result, input IDs, output IDs)


class ToolBox:
    """All tools for one run. `specs()` for the API request, `call()` to run one."""

    def __init__(self, workspace: Workspace, recorder: RunRecorder):
        self.ws = workspace
        self.rec = recorder
        self._tools: dict[str, Tool] = {t.name: t for t in self._build()}

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def specs(self, names: list[str] | None = None) -> list[dict]:
        """Tool definitions in the shape the Claude Messages API expects for `tools=[...]`."""
        chosen = [self._tools[n] for n in (names or self._tools)]
        return [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": json_schema(t.input_model),
            }
            for t in chosen
        ]

    def call(self, name: str, tool_input: dict) -> ToolResult:
        """Run one tool call. Never raises for a bad call: returns an error result instead."""
        tool = self._tools.get(name)
        if tool is None:
            self.rec.log_refusal(name, "no such tool")
            return ToolResult(f"Error: there is no tool called {name!r}.", is_error=True)
        try:
            args = tool.input_model.model_validate(tool_input)
        except ValidationError as e:
            self.rec.log_step(tool.step, tool=name, reason=f"invalid input: {_short(e)}")
            return ToolResult(f"Error: invalid input for {name}: {_short(e)}", is_error=True)
        purpose = getattr(args, "purpose", "")
        try:
            result, inputs, outputs = tool.run(args)
        except ToolError as e:
            self.rec.log_step(tool.step, tool=name, reason=f"{purpose} [rejected: {e}]")
            return ToolResult(f"Error: {e}", is_error=True)
        self.rec.log_step(tool.step, tool=name, inputs=inputs, outputs=outputs, reason=purpose)
        return ToolResult(json.dumps(result, ensure_ascii=False, indent=1))

    # ---- tool table ----------------------------------------------------------------------

    def _build(self) -> list[Tool]:
        tools = [
            Tool(
                "search_regulations",
                "Keyword search over the regulation paragraphs in scope for this case. Returns "
                "paragraph IDs with a short snippet. Use read_regulation_paragraph for full text.",
                SearchRegulationsInput,
                "read",
                self._search_regulations,
            ),
            Tool(
                "read_regulation_paragraph",
                "Full text of one regulation paragraph at one version, with its version and text "
                "hash.",
                ReadRegulationParagraphInput,
                "read",
                self._read_regulation_paragraph,
            ),
            Tool(
                "read_policy_section",
                "Full text of one policy clause, or of every clause in a section.",
                ReadPolicySectionInput,
                "read",
                self._read_policy_section,
            ),
            Tool(
                "search_policy",
                "Keyword search over the policy's clauses. Returns clause IDs with a snippet.",
                SearchPolicyInput,
                "read",
                self._search_policy,
            ),
            Tool(
                "read_register",
                "The bank's obligations register for this policy: each requirement, its "
                "regulation reference, its risk rating and the clauses the bank maps to it.",
                ReadRegisterInput,
                "read",
                self._read_register,
            ),
            Tool(
                "record_finding",
                "Record one draft finding: does the policy meet this requirement? Status is "
                "covered, partly-covered or missing. Every citation needs the exact words relied "
                "on. Findings are drafts for human review. Recording the same requirement again "
                "replaces the earlier draft.",
                RecordFindingInput,
                "re-check",
                self._record_finding,
            ),
        ]
        if self.ws.changes:
            tools += [
                Tool(
                    "read_change_items",
                    "Every paragraph that changed between the two regulation versions: old and "
                    "new text, word diff, effective date, any label already set by code, and "
                    "policy clauses already linked by code (known_links).",
                    ReadChangeItemsInput,
                    "read",
                    self._read_change_items,
                ),
                Tool(
                    "record_change_item",
                    "Record a triage label for one change: substantive, wording-only, unclear "
                    "or renumbering, with a reason quoting the changed words. A human confirms "
                    "every label.",
                    RecordChangeItemInput,
                    "triage",
                    self._record_change_item,
                ),
                Tool(
                    "record_impact_link",
                    "Record that a policy clause is affected by a change, and how you found it.",
                    RecordImpactLinkInput,
                    "impact-map",
                    self._record_impact_link,
                ),
            ]
        return tools

    # ---- read tools ----------------------------------------------------------------------

    def _version(self, version: str | None) -> str:
        v = version or self.ws.default_version
        if v not in self.ws.versions:
            raise ToolError(f"version {v!r} is not in scope; available: {self.ws.versions}")
        return v

    def _search_regulations(self, a: SearchRegulationsInput):
        v = self._version(a.version)
        paras = self.ws.paragraphs_at(v)
        hits = keyword_search(a.query, [(p.para_id, p.text) for p in paras], a.limit)
        by_id = {p.para_id: p for p in paras}
        result = {
            "version": v,
            "results": [
                {
                    "para_id": pid,
                    "section": by_id[pid].section,
                    "snippet": _snippet(by_id[pid].text),
                }
                for pid, _ in hits
            ],
        }
        return result, [], []

    def _read_regulation_paragraph(self, a: ReadRegulationParagraphInput):
        v = self._version(a.version)
        p = self.ws.paragraph(a.para_id, v)
        if p is None:
            raise ToolError(f"{a.para_id} does not exist at version {v}")
        return _para_json(p), [f"{p.para_id}@{v}"], []

    def _read_policy_section(self, a: ReadPolicySectionInput):
        clauses = self.ws.section(a.ref)
        if not clauses:
            raise ToolError(f"no clause or section {a.ref!r} in policy {self.ws.policy.policy_id}")
        result = {
            "policy_id": self.ws.policy.policy_id,
            "version": self.ws.policy.version,
            "clauses": [
                {
                    "clause_id": c.clause_id,
                    "section": c.section,
                    "text": c.text,
                    "text_hash": c.text_hash,
                }
                for c in clauses
            ],
        }
        return result, [c.clause_id for c in clauses], []

    def _search_policy(self, a: SearchPolicyInput):
        clauses = self.ws.policy.clauses
        hits = keyword_search(a.query, [(c.clause_id, c.text) for c in clauses], a.limit)
        by_id = {c.clause_id: c for c in clauses}
        return (
            {
                "results": [
                    {
                        "clause_id": cid,
                        "section": by_id[cid].section,
                        "snippet": _snippet(by_id[cid].text),
                    }
                    for cid, _ in hits
                ]
            },
            [],
            [],
        )

    def _read_register(self, a: ReadRegisterInput):
        rows = [
            {
                "req_id": o.req_id,
                "para_id": o.para_id,
                "item": o.item,
                "version": o.version,
                "quote": o.quote,
                "obligation": o.obligation,
                "risk": str(o.risk),
                "mapped_clauses": o.mapped_clauses,
            }
            for o in self.ws.obligations
        ]
        return {"policy_id": self.ws.policy.policy_id, "obligations": rows}, [], []

    def _read_change_items(self, a: ReadChangeItemsInput):
        out = []
        for c in self.ws.changes:
            done = self.rec.change_items.get(c.change_id)
            out.append(
                {
                    "change_id": c.change_id,
                    "kind": str(c.kind),
                    "number": c.number,
                    "old_number": c.old_number,
                    "old_para_id": c.old.para_id if c.old else None,
                    "new_para_id": c.new.para_id if c.new else None,
                    "old_text": c.old.text if c.old else None,
                    "new_text": c.new.text if c.new else None,
                    "word_diff": c.word_diff,
                    "effective": c.effective.isoformat() if c.effective else None,
                    "labelled_by_code": str(done.triage_label)
                    if done and done.triage_by == "code"
                    else None,
                    "known_links": [
                        {"clause_id": k.clause_id, "route": k.route} for k in c.known_links
                    ],
                }
            )
        return (
            {"as_of": self.ws.as_of.isoformat() if self.ws.as_of else None, "changes": out},
            [c.change_id for c in self.ws.changes],
            [],
        )

    # ---- record tools --------------------------------------------------------------------

    def _cite(self, c: CiteInput, kind: str) -> Citation:
        if kind == "regulation":
            if c.ref.split(":", 1)[0] != self.ws.regulation_doc:
                raise ToolError(
                    f"{c.ref}: regulation citations must be to {self.ws.regulation_doc}"
                )
            v = self._version(c.version)
            p = self.ws.paragraph(c.ref, v)
            if p is None:
                raise ToolError(f"{c.ref} does not exist at version {v}")
            text, version, h = p.text, v, p.text_hash
            if c.item and c.item not in text:
                raise ToolError(f"{c.ref} has no item {c.item}")
        else:
            clause = self.ws.clause(c.ref)
            if clause is None:
                raise ToolError(f"{c.ref} is not a clause of {self.ws.policy.policy_id}")
            if c.item:
                raise ToolError(f"{c.ref}: 'item' is only for regulation citations")
            text, version, h = clause.text, clause.version, clause.text_hash
        if normalise(c.quote) not in normalise(text):
            raise ToolError(
                f"quote not found in {c.ref}@{version}. Copy the words exactly from the text."
            )
        try:
            return Citation(
                kind=kind, ref=c.ref, item=c.item, version=version, text_hash=h, quote=c.quote
            )
        except ValidationError as e:
            raise ToolError(_short(e)) from e

    def _record_finding(self, a: RecordFindingInput):
        reg = [self._cite(c, "regulation") for c in a.regulation_citations]
        pol = [self._cite(c, "policy") for c in a.policy_citations]
        if a.change_id is not None:
            change = self.ws.change(a.change_id)
            if change is None:
                raise ToolError(f"no change {a.change_id!r}; see read_change_items")
            if a.severity_quote and (
                change.new is None or normalise(a.severity_quote) not in normalise(change.new.text)
            ):
                raise ToolError("severity_quote must be words from the change's new text")
        fid = make_finding_id(self.ws.mode, a.requirement_id, self.ws.policy.policy_id, a.change_id)
        try:
            finding = Finding(
                finding_id=fid,
                mode=self.ws.mode,
                requirement_id=a.requirement_id,
                policy_id=self.ws.policy.policy_id,
                status=a.status,
                regulation_citations=reg,
                policy_citations=pol,
                reason=a.reason,
                change_id=a.change_id,
                severity=a.severity,
                severity_quote=a.severity_quote,
                step_id=self._next_step_id(),
            )
        except ValidationError as e:
            raise ToolError(_short(e)) from e
        replaced = fid in self.rec.findings
        self.rec.put_finding(finding)
        inputs = [c.citation_id for c in reg + pol]
        return (
            {"finding_id": fid, "review": "pending", "replaced_earlier_draft": replaced},
            inputs,
            [fid],
        )

    def _record_change_item(self, a: RecordChangeItemInput):
        change = self.ws.change(a.change_id)
        if change is None:
            raise ToolError(f"no change {a.change_id!r}; see read_change_items")
        done = self.rec.change_items.get(a.change_id)
        if done and done.triage_by == "code":
            raise ToolError(f"{a.change_id} was already labelled by code as {done.triage_label}")
        item = ChangeItem(
            change_id=change.change_id,
            kind=change.kind.value,
            old_cite=_auto_cite(change.old) if change.old else None,
            new_cite=_auto_cite(change.new) if change.new else None,
            triage_label=TriageLabel(a.triage_label),
            triage_by="agent",
            triage_reason=a.triage_reason,
            step_id=self._next_step_id(),
        )
        self.rec.put_change_item(item)
        return (
            {"change_id": change.change_id, "triage_label": a.triage_label},
            [],
            [change.change_id],
        )

    def _record_impact_link(self, a: RecordImpactLinkInput):
        change = self.ws.change(a.change_id)
        if change is None:
            raise ToolError(f"no change {a.change_id!r}; see read_change_items")
        clause = self.ws.clause(a.clause_ref)
        if clause is None:
            raise ToolError(f"{a.clause_ref} is not a clause of {self.ws.policy.policy_id}")
        if a.route != "semantic-search" and not any(
            k.clause_id == a.clause_ref and k.route == a.route for k in change.known_links
        ):
            raise ToolError(
                f"{a.clause_ref} is not a known {a.route} link for this change; "
                "use route 'semantic-search' for clauses you found yourself"
            )
        if a.finding_id is not None and a.finding_id not in self.rec.findings:
            raise ToolError(f"no recorded finding {a.finding_id!r}")
        link = ImpactLink(
            change_id=change.change_id,
            policy_clause=Citation(
                kind="policy",
                ref=clause.clause_id,
                version=clause.version,
                text_hash=clause.text_hash,
                quote=" ".join(clause.text.split()[:6]),
            ),
            route=Route(a.route),
            finding_id=a.finding_id,
            step_id=self._next_step_id(),
        )
        self.rec.put_impact_link(link)
        return (
            {"change_id": change.change_id, "clause": clause.clause_id, "route": a.route},
            [clause.clause_id],
            [f"{change.change_id}->{clause.clause_id}"],
        )

    def _next_step_id(self) -> str:
        """The ID `call()` is about to give this tool call's step-log entry."""
        return f"step-{len(self.rec.steps) + 1:04d}"


# ---- helpers --------------------------------------------------------------------------------

STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the this to with "
    "which shall should must may any all such other their".split()
)


def _terms(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOPWORDS]


def keyword_search(query: str, docs: list[tuple[str, str]], limit: int) -> list[tuple[str, float]]:
    """Rank documents by how many query words they contain, rarer words counting more.

    Deliberately simple and predictable (plain code, G-005). Not semantic: 'kill switch' will
    not find 'override mechanism'. The agent is expected to try several wordings.
    """
    q = set(_terms(query))
    if not q or not docs:
        return []
    doc_terms = [(doc_id, Counter(_terms(text))) for doc_id, text in docs]
    df = Counter(t for _, terms in doc_terms for t in set(terms))
    n = len(docs)
    scored = []
    for doc_id, terms in doc_terms:
        s = sum(math.log(1 + n / df[t]) * (1 + math.log(terms[t])) for t in q if terms[t])
        if s > 0:
            scored.append((doc_id, round(s, 3)))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored[:limit]


def _snippet(text: str, n: int = 220) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " ..."


def _para_json(p: Paragraph) -> dict:
    return {
        "para_id": p.para_id,
        "version": p.version,
        "section": p.section,
        "text": p.text,
        "text_hash": p.text_hash,
    }


def _auto_cite(p: Paragraph) -> Citation:
    return Citation(
        kind="regulation",
        ref=p.para_id,
        version=p.version,
        text_hash=p.text_hash,
        quote=" ".join(p.text.split()[:8]),
    )


def _short(e: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(x) for x in err['loc']) or 'input'}: {err['msg']}" for err in e.errors()
    )


def json_schema(model: type[BaseModel]) -> dict:
    """A self-contained JSON Schema for a tool input: `$ref`s inlined, titles removed."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def inline(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                target = defs[node["$ref"].split("/")[-1]]
                return inline({k: v for k, v in target.items()})
            return {k: inline(v) for k, v in node.items() if k != "title"}
        if isinstance(node, list):
            return [inline(x) for x in node]
        return node

    return inline(schema)
