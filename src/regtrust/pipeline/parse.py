"""Turn a regulation PDF into numbered paragraphs.

MAS notices and HKMA guidelines share a layout: numbered paragraphs (6.44, 4.10.2), all-caps
section headings ("6 CUSTOMER DUE DILIGENCE"), amendment tags in square brackets, and footnotes
in a smaller font. The parser relies on those conventions rather than on any one document.

What it removes before reading paragraphs:
  * text set noticeably smaller than the page's body text (footnotes, superscript markers)
  * struck-through text (marked-up versions show deletions this way; underlined insertions stay)
  * lines repeated on most pages (running headers and footers) and bare page numbers
  * table-of-contents pages

What it recognises:
  * paragraph numbers, including inserted ones with a letter suffix (6.14A)
  * section headings ("6 CUSTOMER DUE DILIGENCE", "Chapter 6 – CUSTOMER DUE DILIGENCE") and
    sub-headings ("(IVA) Identification of Beneficiary")
  * annexes, appendices and schedules, whose numbering restarts and gets a prefix (ANNEX-A/1.1)
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from .fetch import sha256_file
from .models import Paragraph, ParsedDocument

NUM = r"\d{1,2}(?:\.\d{1,3}[A-Z]{0,2}){1,3}"
PARA_RE = re.compile(rf"^(?P<num>{NUM})\.?(?:\s+(?P<rest>\S.*))?$")
MARGIN_RE = re.compile(
    rf"^(?P<note>(?:s{{1,2}}\.|Sch\.|Part\b|para\.|r\.|section\b|Cap\.)[^\n]*?)\s+(?P<num>{NUM})\.?\s+(?P<rest>\S.*)$"
)
SECTION_RE = re.compile(r"^(?P<num>\d{1,2})\.?\s+(?P<title>[A-Z][A-Z0-9 ,&'’()/\-–]{3,})$")
CHAPTER_RE = re.compile(r"^Chapter\s+\d{1,2}\s*[-–—:]\s*\S.*$")
SUBHEADING_RE = re.compile(r"^\((?:[IVXL]+[A-Z]?)\)\s+[A-Z][\w ,&'’/()\-–]{2,80}$")
# A heading on a line of its own: "Annex A", "ANNEX B – RECORD KEEPING", "Appendix 1".
# "Schedule 2; in particular ..." (a wrapped line of body text) does not match.
ANNEX_RE = re.compile(
    r"^(?P<label>ANNEX|Annex|APPENDIX|Appendix|SCHEDULE|Schedule)"
    r"(?:\s+(?P<ident>[A-Z]{1,2}|\d{1,2}))?"
    r"(?:\s*[-–—:]\s*\S.*)?$"
)
AMEND_RE = re.compile(r"^\[(?P<tag>[^\]]{4,200})\]$")
TOC_LINE_RE = re.compile(r"(?:\.{3,}|…+|\s)\s*\d{1,3}$")
PAGE_NUMBER_RE = re.compile(r"^(?:Page\s+)?\d{1,3}(?:\s+of\s+\d{1,3})?$", re.IGNORECASE)

SMALL_FONT_RATIO = 0.82
BOILERPLATE_SHARE = 0.5
# A horizontal rule counts as a strike-through when it crosses a character's middle band.
STRIKE_BAND = (0.3, 0.75)
MAX_RULE_THICKNESS = 2.0


@dataclass
class Line:
    text: str
    page: int


def _body_size(chars: list[dict]) -> float:
    sizes = Counter(round(c.get("size", 0), 1) for c in chars if c.get("text", "").strip())
    return sizes.most_common(1)[0][0] if sizes else 0.0


def _horizontal_rules(page: pdfplumber.page.Page) -> list[tuple[float, float, float]]:
    """(x0, x1, y) of thin horizontal lines and rectangles, in top-down page coordinates."""
    rules = []
    for obj in [*page.lines, *page.rects]:
        if abs(obj["bottom"] - obj["top"]) <= MAX_RULE_THICKNESS and obj["x1"] - obj["x0"] > 2:
            rules.append((obj["x0"], obj["x1"], (obj["top"] + obj["bottom"]) / 2))
    return rules


def _is_struck(char: dict, rules: list[tuple[float, float, float]]) -> bool:
    centre = (char["x0"] + char["x1"]) / 2
    height = char["bottom"] - char["top"]
    low, high = char["top"] + STRIKE_BAND[0] * height, char["top"] + STRIKE_BAND[1] * height
    return any(x0 <= centre <= x1 and low <= y <= high for x0, x1, y in rules)


def _page_lines(page: pdfplumber.page.Page) -> list[str]:
    size = _body_size(page.chars)
    rules = _horizontal_rules(page)

    def keep(obj: dict) -> bool:
        if obj.get("object_type") != "char":
            return True
        if size and obj.get("size", size) < size * SMALL_FONT_RATIO:
            return False
        return not (rules and _is_struck(obj, rules))

    text = page.filter(keep).extract_text() or ""
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _is_toc_page(lines: list[str]) -> bool:
    head = " ".join(lines[:6]).lower()
    if "contents" not in head:
        return False
    toc_like = sum(1 for ln in lines if TOC_LINE_RE.search(ln))
    return toc_like >= max(3, len(lines) // 3)


def _shape(line: str) -> str:
    """Lines that differ only in digits (e.g. 'Page 3', 'Page 4') count as the same line."""
    return re.sub(r"\d+", "#", line)


def read_lines(pdf_path: Path) -> tuple[list[Line], int]:
    """Return body lines in reading order with boilerplate removed, plus the page count."""
    with pdfplumber.open(pdf_path) as pdf:
        pages = [_page_lines(p) for p in pdf.pages]
    page_count = len(pages)

    counts = Counter(shape for lines in pages for shape in {_shape(ln) for ln in lines})
    boilerplate = (
        {s for s, n in counts.items() if n >= BOILERPLATE_SHARE * page_count}
        if page_count >= 3
        else set()
    )

    out: list[Line] = []
    for number, lines in enumerate(pages, start=1):
        if _is_toc_page(lines):
            continue
        for ln in lines:
            if _shape(ln) in boilerplate or PAGE_NUMBER_RE.match(ln):
                continue
            out.append(Line(ln, number))
    return out, page_count


def _sort_key(number: str) -> tuple[tuple[int, str], ...]:
    """'6.14A' -> ((6, ''), (14, 'A')), so that 6.14 < 6.14A < 6.14B < 6.15."""
    parts = []
    for part in number.split("."):
        m = re.fullmatch(r"(\d+)([A-Z]*)", part)
        assert m, number
        parts.append((int(m[1]), m[2]))
    return tuple(parts)


def _join(text: str, more: str) -> str:
    if text.endswith("-") and more[:1].islower():
        return text[:-1] + more
    return f"{text} {more}" if text else more


def parse_lines(
    lines: Iterable[Line], doc_id: str, version: str, *, margin_notes: bool = False
) -> tuple[list[Paragraph], int]:
    """Group lines into numbered paragraphs. Returns paragraphs and unassigned body characters."""
    paragraphs: list[Paragraph] = []
    current: Paragraph | None = None
    section: str | None = None
    base_section: str | None = None
    prefix = ""
    last_key: tuple[tuple[int, str], ...] = ()
    unassigned = 0

    def flush() -> None:
        nonlocal current
        if current is not None:
            current.text = " ".join(current.text.split())
            paragraphs.append(current)
            current = None

    for line in lines:
        text = line.text

        if m := AMEND_RE.match(text):
            if current is not None:
                current.amended_by.append(m["tag"].strip())
            continue

        if m := ANNEX_RE.match(text):
            flush()
            label = m["label"].upper()
            prefix = f"{label}-{m['ident']}/" if m["ident"] else f"{label}/"
            section = base_section = text
            last_key = ()
            continue

        if m := SECTION_RE.match(text):
            flush()
            section = base_section = f"{m['num']} {m['title'].strip()}"
            continue

        if CHAPTER_RE.match(text):
            flush()
            section = base_section = text
            continue

        if SUBHEADING_RE.match(text):
            flush()
            section = f"{base_section} > {text}" if base_section else text
            continue

        note = None
        m = MARGIN_RE.match(text) if margin_notes else None
        if m:
            note = m["note"].strip()
        else:
            m = PARA_RE.match(text)

        if m:
            key = _sort_key(m["num"])
            # Accept a new paragraph only if numbering moves forward. This rejects numbers that
            # happen to start a wrapped line, e.g. "2.5 per cent of the capital ...".
            if key > last_key:
                flush()
                current = Paragraph(
                    doc_id=doc_id,
                    version=version,
                    number=prefix + m["num"],
                    section=section,
                    text=m["rest"] or "",
                    margin_note=note,
                    page=line.page,
                )
                last_key = key
                continue

        if current is not None:
            current.text = _join(current.text, text)
        else:
            unassigned += len(text)

    flush()
    return paragraphs, unassigned


def parse_pdf(
    pdf_path: Path, doc_id: str, version: str, *, margin_notes: bool = False
) -> ParsedDocument:
    lines, page_count = read_lines(pdf_path)
    paragraphs, unassigned = parse_lines(lines, doc_id, version, margin_notes=margin_notes)
    return ParsedDocument(
        doc_id=doc_id,
        version=version,
        sha256=sha256_file(pdf_path),
        page_count=page_count,
        paragraphs=paragraphs,
        unnumbered_text_chars=unassigned,
    )
