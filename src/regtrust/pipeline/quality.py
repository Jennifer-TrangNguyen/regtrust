"""Data-quality checks on a parsed regulation. Errors block ingestion; warnings are reported."""

from __future__ import annotations

import re
from collections import Counter

from .models import ParsedDocument, QualityIssue, Severity

MIN_PARAGRAPH_CHARS = 20
MAX_UNNUMBERED_SHARE = 0.3


def _parent_and_last(number: str) -> tuple[str, int]:
    """'ANNEX-A/6.14B' -> ('ANNEX-A/6', 14). A letter suffix marks an inserted paragraph, so
    6.14A counts as 14 and does not open a gap before 6.15."""
    prefix, _, rest = number.rpartition("/")
    head, _, last = rest.rpartition(".")
    digits = re.match(r"\d+", last)
    assert digits, number
    return f"{prefix}/{head}" if prefix else head, int(digits[0])


def check(doc: ParsedDocument, previous_sha256: str | None = None) -> list[QualityIssue]:
    issues: list[QualityIssue] = []

    if not doc.paragraphs:
        issues.append(
            QualityIssue(
                check="empty_parse",
                severity=Severity.ERROR,
                message=f"No numbered paragraphs found in {doc.page_count} pages",
            )
        )
        return issues

    counts = Counter(p.number for p in doc.paragraphs)
    for number, n in counts.items():
        if n > 1:
            issues.append(
                QualityIssue(
                    check="duplicate_number",
                    severity=Severity.ERROR,
                    message=f"Paragraph {number} appears {n} times",
                    para_id=f"{doc.doc_id}:{number}",
                )
            )

    last_in_parent: dict[str, int] = {}
    for p in doc.paragraphs:
        parent, last = _parent_and_last(p.number)
        prev = last_in_parent.get(parent)
        if prev is not None and last > prev + 1:
            missing = ", ".join(f"{parent.rsplit('/', 1)[-1]}.{i}" for i in range(prev + 1, last))
            issues.append(
                QualityIssue(
                    check="numbering_gap",
                    severity=Severity.WARNING,
                    message=f"Expected {missing} before {p.number}",
                    para_id=p.para_id,
                )
            )
        last_in_parent[parent] = last

    for p in doc.paragraphs:
        if len(p.text) < MIN_PARAGRAPH_CHARS and "deleted" not in p.text.lower():
            issues.append(
                QualityIssue(
                    check="short_paragraph",
                    severity=Severity.WARNING,
                    message=f"Paragraph {p.number} has only {len(p.text)} characters: {p.text!r}",
                    para_id=p.para_id,
                )
            )

    numbered = sum(len(p.text) for p in doc.paragraphs)
    total = numbered + doc.unnumbered_text_chars
    if total and doc.unnumbered_text_chars / total > MAX_UNNUMBERED_SHARE:
        issues.append(
            QualityIssue(
                check="low_coverage",
                severity=Severity.WARNING,
                message=(
                    f"{doc.unnumbered_text_chars / total:.0%} of body text sits outside numbered "
                    "paragraphs; the layout may not match the parser"
                ),
            )
        )

    if previous_sha256 and previous_sha256 == doc.sha256:
        issues.append(
            QualityIssue(
                check="same_file",
                severity=Severity.WARNING,
                message="This version's file is identical to the previous version's",
            )
        )

    return issues
