"""The output contract between Layer 1 and everything that checks it.

A Layer 1 run, in either mode, writes one `RunOutput` as JSON. The GapBench harness scores it
offline; Layer 2 will read the same file live. Nothing here is the agent itself: these are the
shapes the agent's tools must produce.

Stable IDs (governance log G-008, G-027):
  - a citation ID is derived from what it points at, so the same paragraph text at the same
    version always gets the same ID, in every run;
  - a finding ID is derived from what the finding is about (mode, requirement, policy, change),
    so two runs on the same inputs produce comparable findings;
  - a change ID follows the design doc: chg:<doc>:<from>..<to>:<number>.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, computed_field, model_validator


def normalise(text: str) -> str:
    """The normalisation used for every text hash: collapse whitespace, lower-case.

    Must stay identical to `Paragraph.text_hash` in the pipeline, or citations stop resolving.
    """
    return " ".join(text.split()).lower()


def text_hash(text: str) -> str:
    return hashlib.sha256(normalise(text).encode()).hexdigest()[:16]


def _short_hash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


# ---- enums ----------------------------------------------------------------------------------


class Mode(StrEnum):
    FULL_REVIEW = "full-review"
    CHANGE = "change"


class Status(StrEnum):
    COVERED = "covered"
    PARTLY_COVERED = "partly-covered"
    MISSING = "missing"

    @property
    def is_gap(self) -> bool:
        return self is not Status.COVERED


class Severity(StrEnum):
    """Rubric levels from the change-mode design doc, section 5. S1 to S4 are also the risk
    ratings in the obligations register, so one hard rule ("never miss an S4") works in both
    modes. S0 is for relaxations (a duty removed or narrowed) and is never a register rating
    (G-032)."""

    S0 = "S0"
    S1 = "S1"
    S2 = "S2"
    S3 = "S3"
    S4 = "S4"

    @property
    def level(self) -> int:
        return int(self.value[1])


class TriageLabel(StrEnum):
    RENUMBERING = "renumbering"
    WORDING_ONLY = "wording-only"
    SUBSTANTIVE = "substantive"
    UNCLEAR = "unclear"


class Route(StrEnum):
    PRIOR_LINK = "prior-link"
    EXPLICIT_REFERENCE = "explicit-reference"
    SEMANTIC_SEARCH = "semantic-search"
    HUMAN_ADDED = "human-added"


class ReviewState(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"


# ---- citations ------------------------------------------------------------------------------

ITEM_RE = re.compile(r"^\([a-z]{1,4}\)$")


class Citation(BaseModel):
    """A pointer to exact text the agent read: a regulation paragraph or a policy clause.

    `ref` is the pipeline's paragraph ID (`mas-airm:5.25`) or a policy clause ID
    (`kb-ai-policy:7.3`). `item` narrows a regulation citation to a lettered item, e.g. "(c)".
    `quote` is the words the finding relies on; code checks they occur in the cited text.
    """

    kind: Literal["regulation", "policy"]
    ref: str = Field(pattern=r"^[a-z0-9-]+:[0-9]+[A-Z]?(\.[0-9]+[A-Z]?)*$")
    item: str | None = None
    version: str
    text_hash: str = Field(pattern=r"^[0-9a-f]{16}$")
    quote: str = Field(min_length=1)

    @model_validator(mode="after")
    def _item_shape(self) -> Citation:
        if self.item is not None and not ITEM_RE.match(self.item):
            raise ValueError(f"item must look like '(c)', got {self.item!r}")
        return self

    @computed_field
    @property
    def citation_id(self) -> str:
        return "cit:" + _short_hash(
            self.kind, self.ref, self.item or "", self.version, self.text_hash
        )

    @property
    def doc_id(self) -> str:
        return self.ref.split(":", 1)[0]

    @property
    def number(self) -> str:
        return self.ref.split(":", 1)[1]


def requirement_id(para_id: str, item: str | None = None) -> str:
    """`mas-airm:5.25` + `(c)` -> `mas-airm:5.25(c)`."""
    return para_id + (item or "")


def make_finding_id(
    mode: Mode | str, requirement: str, policy_id: str, change_id: str | None = None
) -> str:
    """Stable across runs: the same question about the same policy gets the same ID."""
    return "fnd:" + _short_hash(str(mode), requirement, policy_id, change_id or "")


def make_change_id(doc_id: str, from_version: str, to_version: str, number: str) -> str:
    return f"chg:{doc_id}:{from_version}..{to_version}:{number}"


# ---- records --------------------------------------------------------------------------------


class Finding(BaseModel):
    """One answer to "does this policy meet this requirement?", in either mode."""

    finding_id: str
    mode: Mode
    requirement_id: str = Field(
        description="e.g. mas-airm:5.25(c); in change mode the changed paragraph"
    )
    policy_id: str
    status: Status
    regulation_citations: list[Citation] = Field(min_length=1)
    policy_citations: list[Citation] = Field(
        default_factory=list, description="Required unless status is missing"
    )
    reason: str = Field(min_length=1, description="One or two sentences a reviewer can check")
    change_id: str | None = None
    severity: Severity | None = Field(default=None, description="Change mode: rubric level")
    severity_quote: str | None = Field(
        default=None, description="Change mode: words in the new paragraph that justify severity"
    )
    step_id: str
    review: ReviewState = ReviewState.PENDING
    reviewed_by: str | None = None
    reviewed_on: datetime | None = None

    @model_validator(mode="after")
    def _shape(self) -> Finding:
        if self.status is not Status.MISSING and not self.policy_citations:
            raise ValueError(f"{self.finding_id}: a {self.status} finding must cite the policy")
        if any(c.kind != "regulation" for c in self.regulation_citations):
            raise ValueError(f"{self.finding_id}: regulation_citations must be regulation kind")
        if any(c.kind != "policy" for c in self.policy_citations):
            raise ValueError(f"{self.finding_id}: policy_citations must be policy kind")
        if self.mode is Mode.CHANGE and (self.change_id is None or self.severity is None):
            raise ValueError(f"{self.finding_id}: change-mode findings need change_id and severity")
        return self


class ChangeItem(BaseModel):
    """One changed paragraph in a version pair, with its triage label (design doc 4.3)."""

    change_id: str
    kind: Literal["added", "removed", "modified", "renumbered"]
    old_cite: Citation | None = None
    new_cite: Citation | None = None
    triage_label: TriageLabel
    triage_by: Literal["code", "agent"]
    triage_reason: str
    step_id: str
    triage_confirmed_by: str | None = None
    triage_confirmed_on: datetime | None = None


class ImpactLink(BaseModel):
    """A policy clause the agent linked to a change, and how it found it (design doc 4.4)."""

    change_id: str
    policy_clause: Citation
    route: Route
    finding_id: str | None = None
    step_id: str


class StepLogEntry(BaseModel):
    """One action in a run (G-014). Every finding, change item and link points to one."""

    step_id: str
    run_id: str
    mode: Mode
    trigger: str = Field(description="'schedule' or the name of the person who started the run")
    step: str = Field(description="Workflow step, e.g. 'triage', 'impact-map', 're-check'")
    tool: str | None = None
    inputs: list[str] = Field(default_factory=list, description="IDs read")
    outputs: list[str] = Field(default_factory=list, description="IDs written")
    model: str | None = None
    model_version: str | None = None
    prompt_version: str | None = None
    rubric_version: str | None = None
    at: datetime
    reason: str = ""


class RunOutput(BaseModel):
    """Everything one Layer 1 run produced. This is the file the harness scores."""

    schema_version: Literal["gapbench-run/1"] = "gapbench-run/1"
    run_id: str
    case_id: str
    mode: Mode
    model: str
    model_version: str
    prompt_version: str
    rubric_version: str | None = None
    started_at: datetime
    findings: list[Finding] = Field(default_factory=list)
    change_items: list[ChangeItem] = Field(default_factory=list)
    impact_links: list[ImpactLink] = Field(default_factory=list)
    steps: list[StepLogEntry] = Field(default_factory=list)
