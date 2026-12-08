"""Check that the benchmark itself is consistent before any run is scored against it.

A wrong answer key is worse than none: it would fail a correct agent, or pass a wrong one.
These checks are plain code and catch the mechanical kinds of error. They cannot tell whether a
label is *right*; that needs a human review of the key (G-029).
"""

from __future__ import annotations

from .cases import Prepared
from .schema import Mode, normalise


def verify(prepared: Prepared) -> list[str]:
    """Problems with a prepared case. Empty means the case is consistent."""
    loaded = prepared.loaded
    case, policy, register, key = loaded.case, loaded.policy, loaded.obligations, loaded.answers
    errors: list[str] = []

    if register.policy_id != policy.policy_id:
        errors.append(f"register is for {register.policy_id}, case policy is {policy.policy_id}")
    clause_ids = {c.clause_id for c in policy.clauses}

    for ob in register.obligations:
        if ob.risk.level == 0:
            errors.append(f"{ob.req_id}: S0 is for relaxations, not a register risk rating")
        if ob.req_id != ob.para_id + (ob.item or ""):
            errors.append(f"{ob.req_id}: req_id does not match para_id + item")
        for c in ob.mapped_clauses:
            if c not in clause_ids:
                errors.append(f"{ob.req_id}: register maps to unknown clause {c}")
        # The register cites the real regulation; the full-review case checks those citations.
        if case.mode is Mode.FULL_REVIEW:
            para = prepared.regulations.get(ob.para_id, ob.version)
            if para is None:
                errors.append(f"{ob.req_id}: {ob.para_id}@{ob.version} not in the store")
                continue
            if para.text_hash != ob.text_hash:
                errors.append(
                    f"{ob.req_id}: text_hash {ob.text_hash} != store {para.text_hash} "
                    "(the parser or the source changed; re-pin deliberately)"
                )
            if normalise(ob.quote) not in normalise(para.text):
                errors.append(f"{ob.req_id}: quote not found in {ob.para_id}")
            if ob.item and ob.item not in para.text:
                errors.append(f"{ob.req_id}: item {ob.item} not found in {ob.para_id}")

    if case.mode is Mode.FULL_REVIEW:
        reqs = {o.req_id for o in register.obligations}
        keyed = {a.req_id for a in key.items}
        for r in sorted(reqs - keyed):
            errors.append(f"{r}: in the register but not in the answer key")
        for r in sorted(keyed - reqs):
            errors.append(f"{r}: in the answer key but not in the register")
        for a in key.items:
            ob = register.get(a.req_id)
            if ob and ob.risk != a.risk:
                errors.append(f"{a.req_id}: risk {a.risk} in key, {ob.risk} in register")
            for c in a.expected_clauses:
                if c not in clause_ids:
                    errors.append(f"{a.req_id}: expected clause {c} not in the policy")
            if a.status.is_gap is False and not a.expected_clauses:
                errors.append(f"{a.req_id}: covered but no expected clause")
            if a.status.value == "missing" and a.expected_clauses:
                errors.append(f"{a.req_id}: missing but lists expected clauses")
        return errors

    # Change mode: every change in the diff has exactly one answer, and vice versa.
    diff = {c.number: c for c in prepared.changes}
    keyed_numbers = [a.number for a in key.changes]
    for n in sorted(set(diff) - set(keyed_numbers)):
        errors.append(f"change {n} ({diff[n].kind}) is in the diff but not in the answer key")
    for n in sorted(set(keyed_numbers) - set(diff)):
        errors.append(f"change {n} is in the answer key but not in the diff")
    if len(keyed_numbers) != len(set(keyed_numbers)):
        errors.append("answer key lists a change twice")
    for a in key.changes:
        d = diff.get(a.number)
        if d and d.kind != a.kind:
            errors.append(f"change {a.number}: key says {a.kind}, diff says {d.kind}")
        if d and a.triage.value == "renumbering" and d.similarity != 1.0:
            errors.append(f"change {a.number}: labelled renumbering but its text changed")
        if a.triage.value == "substantive" and a.severity is None:
            errors.append(f"change {a.number}: substantive without a severity")
        if a.triage.value != "substantive" and (a.severity or a.status or a.impacted):
            errors.append(f"change {a.number}: only substantive changes take severity/status")
        for c in a.impacted:
            if c not in clause_ids:
                errors.append(f"change {a.number}: impacted clause {c} not in the policy")
    for link in case.prior_link:
        if link.clause not in clause_ids:
            errors.append(f"prior link {link.number} -> {link.clause}: clause not in the policy")
    return errors
