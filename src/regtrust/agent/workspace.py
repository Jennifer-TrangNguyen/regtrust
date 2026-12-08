"""What the agent is allowed to see for one GapBench case, and nothing more.

A `Workspace` is built from a prepared case, but it copies only the agent-visible parts: the
case brief, the fictional policy, the obligations register, the regulation paragraphs in scope
and (in change mode) the diff. It never holds the answer key, so no tool can leak it
(governance log G-033).

Regulation scope:
  - full review: the one version the case names (e.g. `mas-airm@2026-10-07`). Other versions
    are not visible, so the agent cannot cite a superseded text by accident.
  - change mode: the old and new version of the (synthetic) amended regulation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from ..gapbench.cases import Obligation, Prepared
from ..gapbench.policies import Policy, PolicyClause
from ..gapbench.schema import Mode, make_change_id
from ..pipeline.models import ChangeKind, Paragraph, ParagraphChange


@dataclass(frozen=True)
class KnownLink:
    """A policy clause linked to a change by plain code, before the agent runs (G-010)."""

    clause_id: str
    route: str  # "prior-link" or "explicit-reference"


@dataclass(frozen=True)
class Change:
    """One changed paragraph, as the agent sees it."""

    change_id: str
    kind: ChangeKind
    number: str
    old_number: str | None
    old: Paragraph | None
    new: Paragraph | None
    similarity: float | None
    word_diff: str | None
    effective: date | None
    known_links: tuple[KnownLink, ...]

    @property
    def is_pure_renumbering(self) -> bool:
        """Identical text under a new number. Labelled by code, never by the agent (step 3a)."""
        return (
            self.kind is ChangeKind.RENUMBERED
            and self.old is not None
            and self.new is not None
            and self.old.text_hash == self.new.text_hash
        )


@dataclass
class Workspace:
    case_id: str
    mode: Mode
    description: str
    as_of: date | None
    policy: Policy
    obligations: list[Obligation]
    regulation_doc: str
    default_version: str
    versions: list[str]
    paragraphs: dict[tuple[str, str], Paragraph] = field(default_factory=dict)
    changes: list[Change] = field(default_factory=list)

    # ---- building ------------------------------------------------------------------------

    @classmethod
    def from_prepared(cls, prepared: Prepared) -> Workspace:
        case = prepared.case
        loaded = prepared.loaded
        syn = case.synthetic
        if syn:
            doc, versions, default = syn.doc_id, [syn.from_version, syn.to_version], syn.to_version
        else:
            assert case.regulation and case.regulation_version
            doc, versions = case.regulation, [case.regulation_version]
            default = case.regulation_version

        ws = cls(
            case_id=case.case_id,
            mode=case.mode,
            description=case.description,
            as_of=case.as_of,
            policy=loaded.policy,
            obligations=list(loaded.obligations.obligations),
            regulation_doc=doc,
            default_version=default,
            versions=versions,
        )
        # Copy only the in-scope versions out of the harness's regulation index.
        for (para_id, version), p in prepared.regulations._paras.items():
            if para_id.startswith(doc + ":") and version in versions:
                ws.paragraphs[(para_id, version)] = p

        if syn:
            for ch in prepared.changes:
                ws.changes.append(ws._change(ch, prepared, syn.from_version, syn.to_version))
        return ws

    def _change(self, ch: ParagraphChange, prepared: Prepared, v_from: str, v_to: str) -> Change:
        syn = prepared.case.synthetic
        assert syn is not None
        old_no = ch.old_number or ch.number
        old = (
            None
            if ch.kind is ChangeKind.ADDED
            else self.paragraph(f"{self.regulation_doc}:{old_no}", v_from)
        )
        new = None if ch.kind is ChangeKind.REMOVED else self.paragraph(ch.para_id, v_to)
        links: list[KnownLink] = []
        for pl in prepared.case.prior_link:
            if pl.number in (ch.number, old_no):
                links.append(KnownLink(pl.clause, "prior-link"))
        for clause in self.policy.clauses:
            if any(refers_to(clause.text, n) for n in {ch.number, old_no}):
                if clause.clause_id not in {k.clause_id for k in links}:
                    links.append(KnownLink(clause.clause_id, "explicit-reference"))
        return Change(
            change_id=make_change_id(self.regulation_doc, v_from, v_to, ch.number),
            kind=ch.kind,
            number=ch.number,
            old_number=ch.old_number,
            old=old,
            new=new,
            similarity=ch.similarity,
            word_diff=ch.word_diff,
            effective=syn.effective_for(ch.number),
            known_links=tuple(links),
        )

    # ---- lookups used by the tools -------------------------------------------------------

    def brief(self) -> dict:
        """The facts about the case the core can put in its first message to the model."""
        return {
            "case_id": self.case_id,
            "mode": str(self.mode),
            "description": self.description,
            "as_of": self.as_of.isoformat() if self.as_of else None,
            "policy_id": self.policy.policy_id,
            "policy_title": self.policy.title,
            "policy_version": self.policy.version,
            "regulation": self.regulation_doc,
            "regulation_versions": self.versions,
            "default_regulation_version": self.default_version,
            "obligations": len(self.obligations),
            "changes": len(self.changes),
        }

    def paragraph(self, para_id: str, version: str | None = None) -> Paragraph | None:
        return self.paragraphs.get((para_id, version or self.default_version))

    def paragraphs_at(self, version: str | None = None) -> list[Paragraph]:
        v = version or self.default_version
        return [p for (_, ver), p in self.paragraphs.items() if ver == v]

    def clause(self, clause_id: str) -> PolicyClause | None:
        doc, _, number = clause_id.partition(":")
        if doc != self.policy.policy_id:
            return None
        return self.policy.clause(number)

    def section(self, clause_id: str) -> list[PolicyClause]:
        """`kb-ai-policy:7.3` gives one clause; `kb-ai-policy:7` gives every clause in 7."""
        exact = self.clause(clause_id)
        if exact:
            return [exact]
        doc, _, prefix = clause_id.partition(":")
        if doc != self.policy.policy_id or not prefix:
            return []
        return [c for c in self.policy.clauses if c.number.startswith(prefix + ".")]

    def change(self, change_id: str) -> Change | None:
        return next((c for c in self.changes if c.change_id == change_id), None)


def refers_to(text: str, number: str) -> bool:
    """Does the text name a paragraph number, as in "paragraph 5.23"? Plain code (G-010)."""
    pattern = (
        r"\b(?:paragraphs?|para\.?)\s+"
        r"(?:[0-9.()A-Za-z]+(?:,|\s+and|\s+to)\s+)*"  # "paragraphs 5.21, 5.22 and 5.23"
        + re.escape(number)
        + r"(?![0-9A-Z]|\.[0-9])"
    )
    return re.search(pattern, text, flags=re.IGNORECASE) is not None
