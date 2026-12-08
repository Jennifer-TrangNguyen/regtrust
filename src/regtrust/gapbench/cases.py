"""Load GapBench cases, registers and answer keys, and build synthetic regulation versions.

Layout of the `gapbench/` directory:

    cases/<case>.toml       what the agent is given (agent-visible)
    policies/<policy>.md    fictional bank policies (agent-visible)
    registers/<reg>.toml    the bank's obligations register (agent-visible)
    answers/<case>.toml     the answer key (harness only: the agent must never read it)
    thresholds.toml         pass marks and hard rules

Regulation text is never committed. Full-review cases cite the local regulation store.
Change-mode cases describe a synthetic amendment as edits to a real version; `build_synthetic`
applies them to the local copy, under a separate doc ID so it cannot pass for the real thing.
"""

from __future__ import annotations

import tomllib
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field

from ..pipeline.diff import diff_versions
from ..pipeline.models import ChangeKind, Paragraph, ParagraphChange
from ..pipeline.store import Store
from .policies import Policy, load_policy
from .schema import Mode, Severity, Status, TriageLabel, make_change_id, normalise

DEFAULT_ROOT = Path(__file__).resolve().parents[3] / "gapbench"


# ---- register -------------------------------------------------------------------------------


class Obligation(BaseModel):
    req_id: str
    para_id: str
    item: str | None
    version: str
    text_hash: str
    quote: str
    obligation: str
    risk: Severity
    mapped_clauses: list[str]


class Register(BaseModel):
    register_id: str
    version: str
    policy_id: str
    regulation: str
    regulation_version: str
    obligations: list[Obligation]

    def get(self, req_id: str) -> Obligation | None:
        return next((o for o in self.obligations if o.req_id == req_id), None)


def load_register(path: Path) -> Register:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    if raw.get("fictional") is not True:
        raise ValueError(f"{path.name}: GapBench registers must be marked fictional = true")
    obligations = [Obligation(**{**o, "item": o.get("item") or None}) for o in raw["obligation"]]
    return Register(
        **{k: raw[k] for k in Register.model_fields if k != "obligations"}, obligations=obligations
    )


# ---- answer keys ----------------------------------------------------------------------------


class FullReviewAnswer(BaseModel):
    req_id: str
    status: Status
    risk: Severity
    expected_clauses: list[str]
    tags: list[str] = Field(default_factory=list)
    rationale: str = ""


class ChangeAnswer(BaseModel):
    number: str
    kind: ChangeKind
    triage: TriageLabel
    severity: Severity | None = None
    impacted: list[str] = Field(default_factory=list)
    status: Status | None = None
    tags: list[str] = Field(default_factory=list)
    rationale: str = ""


class AnswerKey(BaseModel):
    case_id: str
    key_version: str
    labelled_by: str
    items: list[FullReviewAnswer] = Field(default_factory=list)
    changes: list[ChangeAnswer] = Field(default_factory=list)


def load_answers(path: Path) -> AnswerKey:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    changes = [
        ChangeAnswer(**{**c, "status": c.get("status") or None}) for c in raw.get("change", [])
    ]
    return AnswerKey(
        case_id=raw["case_id"],
        key_version=raw["key_version"],
        labelled_by=raw["labelled_by"],
        items=[FullReviewAnswer(**i) for i in raw.get("item", [])],
        changes=changes,
    )


# ---- cases ----------------------------------------------------------------------------------


class SyntheticOp(BaseModel):
    op: str
    number: str | None = None
    find: str | None = None
    replace: str | None = None
    after: str | None = None
    text: str | None = None
    map: dict[str, str] | None = None


class VersionPair(BaseModel):
    """Two versions of one regulation that a change-mode case compares."""

    doc_id: str
    from_version: str
    to_version: str
    issued: date
    effective: date | None = None
    effective_by_paragraph: dict[str, date] = Field(default_factory=dict)

    def effective_for(self, number: str) -> date | None:
        return self.effective_by_paragraph.get(number, self.effective)


class Synthetic(VersionPair):
    """A fictional amendment, written as edits to a real version (see build_synthetic)."""

    base_doc: str
    base_version: str
    op: list[SyntheticOp]


class PriorLink(BaseModel):
    number: str
    clause: str


class Case(BaseModel):
    case_id: str
    mode: Mode
    description: str
    policy: str
    register_path: str = Field(alias="register")
    answers: str
    regulation: str | None = None
    regulation_version: str | None = None
    as_of: date | None = None
    synthetic: Synthetic | None = None
    pair: VersionPair | None = Field(
        default=None, description="A real version pair, both versions in the regulation store"
    )
    prior_link: list[PriorLink] = Field(default_factory=list)

    @property
    def versions(self) -> VersionPair | None:
        """The version pair of a change-mode case, synthetic or real."""
        return self.synthetic or self.pair

    @property
    def regulation_doc(self) -> str:
        return self.versions.doc_id if self.versions else str(self.regulation)


class LoadedCase(BaseModel):
    """A case with its policy, register and answer key read from disk."""

    case: Case
    policy: Policy
    obligations: Register
    answers: AnswerKey


def load_case(case_id: str, root: Path = DEFAULT_ROOT) -> LoadedCase:
    raw = tomllib.loads((root / "cases" / f"{case_id}.toml").read_text(encoding="utf-8"))
    if raw.get("fictional") is not True:
        raise ValueError(f"{case_id}: GapBench cases must be marked fictional = true")
    case = Case(**raw)
    if case.case_id != case_id:
        raise ValueError(f"{case_id}.toml declares case_id {case.case_id!r}")
    answers = load_answers(root / case.answers)
    if answers.case_id != case_id:
        raise ValueError(f"answer key {case.answers} is for {answers.case_id!r}, not {case_id!r}")
    return LoadedCase(
        case=case,
        policy=load_policy(root / case.policy),
        obligations=load_register(root / case.register_path),
        answers=answers,
    )


def list_cases(root: Path = DEFAULT_ROOT) -> list[str]:
    return sorted(p.stem for p in (root / "cases").glob("*.toml"))


# ---- synthetic amendments -------------------------------------------------------------------


def _relabel(p: Paragraph, doc_id: str, version: str, **changes: str) -> Paragraph:
    return p.model_copy(update={"doc_id": doc_id, "version": version, **changes})


def build_synthetic(
    syn: Synthetic, base: list[Paragraph]
) -> tuple[list[Paragraph], list[Paragraph]]:
    """Return (old, new) paragraph lists for a synthetic amendment of `base`.

    `old` is the base text relabelled as `<doc_id>@<from_version>`; `new` has the edits applied.
    Every edit must apply exactly once, so a parser change that alters the base text makes the
    case fail loudly instead of silently testing something else.
    """
    if not base:
        raise ValueError(
            f"{syn.base_doc}@{syn.base_version} is not in the regulation store. "
            f"Run `regtrust import {syn.base_doc} {syn.base_version} <pdf>` and `regtrust ingest`."
        )
    old = [_relabel(p, syn.doc_id, syn.from_version) for p in base]
    new = [_relabel(p, syn.doc_id, syn.to_version) for p in base]

    def index(number: str) -> int:
        for i, p in enumerate(new):
            if p.number == number:
                return i
        raise ValueError(f"synthetic op refers to paragraph {number}, which does not exist")

    for op in syn.op:
        if op.op == "modify":
            assert op.number and op.find is not None and op.replace is not None
            i = index(op.number)
            count = normalise(new[i].text).count(normalise(op.find))
            if count != 1 or op.find not in new[i].text:
                raise ValueError(
                    f"modify {op.number}: 'find' text must occur exactly once (found {count})"
                )
            new[i] = new[i].model_copy(update={"text": new[i].text.replace(op.find, op.replace)})
        elif op.op == "add":
            assert op.number and op.after and op.text
            if any(p.number == op.number for p in new):
                raise ValueError(f"add {op.number}: that number already exists")
            i = index(op.after)
            new.insert(
                i + 1,
                Paragraph(
                    doc_id=syn.doc_id,
                    version=syn.to_version,
                    number=op.number,
                    section=new[i].section,
                    text=op.text,
                    page=new[i].page,
                ),
            )
        elif op.op == "remove":
            assert op.number
            del new[index(op.number)]
        elif op.op == "renumber":
            assert op.map
            for old_no in op.map:
                index(old_no)
            new = [p.model_copy(update={"number": op.map.get(p.number, p.number)}) for p in new]
        else:
            raise ValueError(f"unknown synthetic op {op.op!r}")
    numbers = [p.number for p in new]
    if len(numbers) != len(set(numbers)):
        raise ValueError("synthetic version has duplicate paragraph numbers")
    return old, new


# ---- regulation text the harness can check citations against --------------------------------


class RegulationIndex:
    """Every regulation paragraph a run may cite, by (para_id, version)."""

    def __init__(self) -> None:
        self._paras: dict[tuple[str, str], Paragraph] = {}

    def add(self, paragraphs: list[Paragraph]) -> None:
        for p in paragraphs:
            self._paras[(p.para_id, p.version)] = p

    def get(self, para_id: str, version: str) -> Paragraph | None:
        return self._paras.get((para_id, version))

    def versions_of(self, para_id: str) -> list[str]:
        return sorted(v for (pid, v) in self._paras if pid == para_id)


class Prepared(BaseModel):
    """A loaded case plus the regulation text and (in change mode) the diff it implies."""

    model_config = {"arbitrary_types_allowed": True}

    loaded: LoadedCase
    regulations: RegulationIndex
    changes: list[ParagraphChange] = Field(default_factory=list)

    @property
    def case(self) -> Case:
        return self.loaded.case

    def change_id(self, number: str) -> str:
        pair = self.case.versions
        assert pair is not None
        return make_change_id(pair.doc_id, pair.from_version, pair.to_version, number)


def prepare(loaded: LoadedCase, store: Store) -> Prepared:
    case = loaded.case
    index = RegulationIndex()
    changes: list[ParagraphChange] = []
    if case.synthetic:
        syn = case.synthetic
        old, new = build_synthetic(syn, store.paragraphs(syn.base_doc, syn.base_version))
        index.add(old)
        index.add(new)
        changes = diff_versions(old, new)
    elif case.pair:
        pair = case.pair
        old = store.paragraphs(pair.doc_id, pair.from_version)
        new = store.paragraphs(pair.doc_id, pair.to_version)
        for version, paras in ((pair.from_version, old), (pair.to_version, new)):
            if not paras:
                raise ValueError(
                    f"{pair.doc_id}@{version} is not in the regulation store. "
                    f"Run `regtrust import` and `regtrust ingest` first."
                )
        index.add(old)
        index.add(new)
        changes = diff_versions(old, new)
    else:
        assert case.regulation and case.regulation_version
        paras = store.paragraphs(case.regulation, case.regulation_version)
        if not paras:
            raise ValueError(
                f"{case.regulation}@{case.regulation_version} is not in the regulation store. "
                f"Run `regtrust import` and `regtrust ingest` first."
            )
        index.add(paras)
        # Other versions of the same document, so a citation of a superseded version is caught
        # as "wrong version" rather than "does not exist".
        for version, _, _ in store.versions(case.regulation):
            if version != case.regulation_version:
                index.add(store.paragraphs(case.regulation, version))
    return Prepared(loaded=loaded, regulations=index, changes=changes)
