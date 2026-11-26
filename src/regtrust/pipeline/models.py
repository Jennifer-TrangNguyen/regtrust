"""Typed records that flow through the regulation pipeline."""

from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, Field


class VersionStatus(StrEnum):
    IN_FORCE = "in-force"
    SUPERSEDED = "superseded"
    CONSULTATION = "consultation"


class SourceVersion(BaseModel):
    label: str = Field(
        description="Version label, usually the 'last revised' date, e.g. 2025-06-30"
    )
    status: VersionStatus
    url: str


class SourceDocument(BaseModel):
    id: str
    title: str
    jurisdiction: str
    regulator: str
    topic: str
    page: str
    margin_notes: bool = False
    versions: list[SourceVersion]

    def version(self, label: str) -> SourceVersion:
        for v in self.versions:
            if v.label == label:
                return v
        raise KeyError(f"{self.id} has no version {label!r}")


class Paragraph(BaseModel):
    """One numbered paragraph of a regulation, e.g. MAS Notice 626 paragraph 6.44."""

    doc_id: str
    version: str
    number: str = Field(description="Paragraph number as printed, e.g. '6.44'")
    section: str | None = Field(default=None, description="Heading of the section it sits in")
    text: str
    amended_by: list[str] = Field(
        default_factory=list,
        description="Amendment tags printed under the paragraph, e.g. 'MAS Notice 626 (Amendment) 2025'",
    )
    margin_note: str | None = Field(
        default=None, description="Statutory reference printed in the margin (HKMA style)"
    )
    page: int

    @property
    def para_id(self) -> str:
        """Stable across versions: the same paragraph number keeps the same ID."""
        return f"{self.doc_id}:{self.number}"

    @property
    def text_hash(self) -> str:
        normalised = " ".join(self.text.split()).lower()
        return hashlib.sha256(normalised.encode()).hexdigest()[:16]


class ParsedDocument(BaseModel):
    doc_id: str
    version: str
    sha256: str
    page_count: int
    paragraphs: list[Paragraph]
    unnumbered_text_chars: int = Field(
        default=0, description="Characters of body text that fell outside any numbered paragraph"
    )


class ChangeKind(StrEnum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    RENUMBERED = "renumbered"


class ParagraphChange(BaseModel):
    para_id: str
    number: str
    old_number: str | None = Field(default=None, description="Only for renumbered paragraphs")
    kind: ChangeKind
    old_text: str | None = None
    new_text: str | None = None
    similarity: float | None = Field(
        default=None, description="0 to 1; only for modified paragraphs"
    )
    word_diff: str | None = Field(default=None, description="Inline diff: [-removed-] {+added+}")


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class QualityIssue(BaseModel):
    check: str
    severity: Severity
    message: str
    para_id: str | None = None
