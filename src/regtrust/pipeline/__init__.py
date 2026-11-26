"""Regulation pipeline: fetch, parse, check, store and diff MAS and HKMA publications."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .diff import diff_versions
from .fetch import fetch_version, raw_path
from .models import ParagraphChange, ParsedDocument, QualityIssue, Severity, SourceDocument
from .parse import parse_pdf
from .quality import check
from .store import Store


@dataclass
class IngestResult:
    doc_id: str
    version: str
    parsed: ParsedDocument | None = None
    issues: list[QualityIssue] = field(default_factory=list)
    stored: bool = False
    error: str | None = None

    @property
    def errors(self) -> list[QualityIssue]:
        return [i for i in self.issues if i.severity == Severity.ERROR]


def ingest_document(doc: SourceDocument, store: Store, data_dir: Path) -> list[IngestResult]:
    """Parse, check and store every downloaded version of one document."""
    store.upsert_document(doc)
    results: list[IngestResult] = []
    previous_sha: str | None = None
    for version in doc.versions:
        result = IngestResult(doc.id, version.label)
        path = raw_path(data_dir, doc.id, version.label)
        if not path.exists():
            result.error = f"Not downloaded yet: {path} (run `regtrust fetch`)"
            results.append(result)
            continue
        try:
            parsed = parse_pdf(path, doc.id, version.label, margin_notes=doc.margin_notes)
        except Exception as e:  # a damaged PDF should not stop the other documents
            result.error = f"Could not parse {path.name}: {e}"
            results.append(result)
            continue
        result.parsed = parsed
        result.issues = check(parsed, previous_sha)
        if not result.errors:
            store.save_version(parsed, version)
            result.stored = True
        previous_sha = parsed.sha256
        results.append(result)
    return results


def diff_document(doc_id: str, store: Store) -> dict[tuple[str, str], list[ParagraphChange]]:
    """Diff each stored version against the one before it, and store the changes."""
    versions = [v for v, _, _ in store.versions(doc_id)]
    out = {}
    for old, new in zip(versions, versions[1:], strict=False):
        changes = diff_versions(store.paragraphs(doc_id, old), store.paragraphs(doc_id, new))
        store.save_changes(doc_id, old, new, changes)
        out[(old, new)] = changes
    return out


__all__ = [
    "IngestResult",
    "Store",
    "diff_document",
    "fetch_version",
    "ingest_document",
    "parse_pdf",
]
