"""Reference runs that test the harness, not the agent.

- `oracle_run` copies the answer key into a run. It must pass every case; if it does not, the
  harness or the key is broken.
- `all_covered_run` says every requirement is covered and every change is wording only: the
  laziest possible agent. It must fail, and fail on the hard rules.

Neither is an agent and neither reads a policy. The real agent core is written separately.
"""

from __future__ import annotations

from datetime import UTC, datetime

from ..pipeline.models import ChangeKind, Paragraph
from .cases import Prepared
from .policies import PolicyClause
from .ranking import RUBRIC_VERSION
from .schema import (
    ChangeItem,
    Citation,
    Finding,
    ImpactLink,
    Mode,
    Route,
    RunOutput,
    Severity,
    Status,
    StepLogEntry,
    TriageLabel,
    make_finding_id,
)

T0 = datetime(2026, 12, 8, tzinfo=UTC)


def _words(text: str, n: int = 8) -> str:
    return " ".join(text.split()[:n])


def reg_cite(p: Paragraph, quote: str | None = None, item: str | None = None) -> Citation:
    return Citation(
        kind="regulation",
        ref=p.para_id,
        item=item,
        version=p.version,
        text_hash=p.text_hash,
        quote=quote or _words(p.text),
    )


def policy_cite(c: PolicyClause) -> Citation:
    return Citation(
        kind="policy",
        ref=c.clause_id,
        version=c.version,
        text_hash=c.text_hash,
        quote=_words(c.text, 6),
    )


class _Run:
    def __init__(self, prepared: Prepared, name: str):
        self.p = prepared
        self.run = RunOutput(
            run_id=f"{name}:{prepared.case.case_id}",
            case_id=prepared.case.case_id,
            mode=prepared.case.mode,
            model=name,
            model_version="n/a",
            prompt_version="n/a",
            rubric_version=RUBRIC_VERSION,
            started_at=T0,
        )

    def step(self, step: str, tool: str, outputs: list[str], reason: str = "") -> str:
        sid = f"step-{len(self.run.steps) + 1:04d}"
        self.run.steps.append(
            StepLogEntry(
                step_id=sid,
                run_id=self.run.run_id,
                mode=self.run.mode,
                trigger="gapbench",
                step=step,
                tool=tool,
                outputs=outputs,
                model=self.run.model,
                at=T0,
                reason=reason,
            )
        )
        return sid

    def clause(self, clause_id: str) -> PolicyClause:
        c = self.p.loaded.policy.clause(clause_id.split(":", 1)[1])
        assert c is not None, clause_id
        return c


def _full_review(prepared: Prepared, name: str, status_of) -> RunOutput:
    r = _Run(prepared, name)
    policy_id = prepared.loaded.policy.policy_id
    key = {a.req_id: a for a in prepared.loaded.answers.items}
    for ob in prepared.loaded.obligations.obligations:
        para = prepared.regulations.get(ob.para_id, ob.version)
        assert para is not None
        a = key[ob.req_id]
        status = status_of(a)
        clauses = a.expected_clauses or ob.mapped_clauses
        fid = make_finding_id(Mode.FULL_REVIEW, ob.req_id, policy_id)
        r.run.findings.append(
            Finding(
                finding_id=fid,
                mode=Mode.FULL_REVIEW,
                requirement_id=ob.req_id,
                policy_id=policy_id,
                status=status,
                regulation_citations=[reg_cite(para, ob.quote, ob.item)],
                policy_citations=[policy_cite(r.clause(c)) for c in clauses]
                if status is not Status.MISSING
                else [],
                reason=a.rationale or "baseline",
                step_id=r.step("re-check", "record_finding", [fid]),
            )
        )
    return r.run


def _change(prepared: Prepared, name: str, lazy: bool) -> RunOutput:
    r = _Run(prepared, name)
    syn = prepared.case.versions
    assert syn is not None
    policy_id = prepared.loaded.policy.policy_id
    key = {a.number: a for a in prepared.loaded.answers.changes}
    for ch in prepared.changes:
        a = key[ch.number]
        cid = prepared.change_id(ch.number)
        old = prepared.regulations.get(
            f"{syn.doc_id}:{ch.old_number or ch.number}", syn.from_version
        )
        new = prepared.regulations.get(ch.para_id, syn.to_version)
        pure_renumber = ch.kind is ChangeKind.RENUMBERED and ch.similarity == 1.0
        if pure_renumber:
            label, by = TriageLabel.RENUMBERING, "code"
        else:
            label, by = (TriageLabel.WORDING_ONLY if lazy else a.triage), "agent"
        r.run.change_items.append(
            ChangeItem(
                change_id=cid,
                kind=ch.kind.value,
                old_cite=reg_cite(old) if old and ch.kind is not ChangeKind.ADDED else None,
                new_cite=reg_cite(new) if new else None,
                triage_label=label,
                triage_by=by,
                triage_reason=a.rationale or "baseline",
                step_id=r.step("triage", "record_change_item", [cid]),
            )
        )
        if lazy or a.triage is not TriageLabel.SUBSTANTIVE:
            continue
        fid = None
        if a.status is not None and new is not None and a.kind is not ChangeKind.REMOVED:
            fid = make_finding_id(Mode.CHANGE, new.para_id, policy_id, cid)
            r.run.findings.append(
                Finding(
                    finding_id=fid,
                    mode=Mode.CHANGE,
                    requirement_id=new.para_id,
                    policy_id=policy_id,
                    status=a.status,
                    regulation_citations=[reg_cite(new)],
                    policy_citations=[policy_cite(r.clause(c)) for c in a.impacted],
                    reason=a.rationale or "baseline",
                    change_id=cid,
                    severity=a.severity or Severity.S1,
                    severity_quote=_words(new.text, 5),
                    step_id=r.step("re-check", "record_finding", [fid]),
                )
            )
        for c in a.impacted:
            r.run.impact_links.append(
                ImpactLink(
                    change_id=cid,
                    policy_clause=policy_cite(r.clause(c)),
                    route=Route.SEMANTIC_SEARCH,
                    finding_id=fid,
                    step_id=r.step("impact-map", "record_impact_link", [cid, c]),
                )
            )
    return r.run


def oracle_run(prepared: Prepared) -> RunOutput:
    if prepared.case.mode is Mode.FULL_REVIEW:
        return _full_review(prepared, "oracle", lambda a: a.status)
    return _change(prepared, "oracle", lazy=False)


def all_covered_run(prepared: Prepared) -> RunOutput:
    if prepared.case.mode is Mode.FULL_REVIEW:
        return _full_review(prepared, "all-covered", lambda a: Status.COVERED)
    return _change(prepared, "all-covered", lazy=True)
