"""Regression tests for layouts found in the real MAS and HKMA documents (first run, Nov 2026).

Each test reproduces one problem seen when parsing the real PDFs, so it cannot come back.
"""

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from regtrust.pipeline.diff import word_diff
from regtrust.pipeline.parse import Line, parse_lines, parse_pdf
from regtrust.pipeline.quality import check


def parse(texts, **kwargs):
    paragraphs, _ = parse_lines([Line(t, 1) for t in texts], "d", "v", **kwargs)
    return paragraphs


def numbers(paragraphs):
    return [p.number for p in paragraphs]


# MAS Notice 626 (2025) inserts paragraphs such as 6.14A, 6.14B and 6.17A.
def test_lettered_paragraph_numbers_are_separate_paragraphs():
    paragraphs = parse(
        [
            "6.14 Where there is one or more beneficial owners, the bank shall identify them.",
            "6.14A For the purposes of identifying the beneficial owners, the bank shall act.",
            "6.14B The bank shall take reasonable measures to verify their identities.",
            "6.15 A bank shall understand the nature of the customer's business.",
            "6.17 For the purposes of paragraph 6.16, a bank shall document the basis.",
            "6.17A Paragraphs 6.17B and 6.17C shall apply where a bank distributes life policies.",
        ]
    )
    assert numbers(paragraphs) == ["6.14", "6.14A", "6.14B", "6.15", "6.17", "6.17A"]
    assert paragraphs[-1].text.startswith("Paragraphs 6.17B and 6.17C")


def test_lettered_numbers_do_not_count_as_numbering_gaps(notice_pdfs):
    doc = parse_pdf(notice_pdfs[0], "d", "v")
    doc.paragraphs = parse(
        [
            "6.14 First paragraph long enough to pass the length check.",
            "6.14A Inserted paragraph long enough to pass the length check.",
            "6.15 Next paragraph long enough to pass the length check.",
        ]
    )
    assert [i for i in check(doc) if i.check == "numbering_gap"] == []


# MAS Notice 626 uses sub-headings such as "(IVA) Identification of Beneficiary" between paragraphs.
def test_roman_numeral_subheading_is_not_glued_to_previous_paragraph():
    paragraphs = parse(
        [
            "6 CUSTOMER DUE DILIGENCE",
            "6.17 A bank shall document the basis for its determination.",
            "(IVA) Identification of Beneficiary",
            "6.17A Paragraphs 6.17B and 6.17C shall apply where a bank distributes life policies.",
        ]
    )
    assert paragraphs[0].text == "A bank shall document the basis for its determination."
    assert paragraphs[1].section == "6 CUSTOMER DUE DILIGENCE > (IVA) Identification of Beneficiary"


# The HKMA guideline has a wrapped line starting "Schedule 2; ..." inside a paragraph.
def test_wrapped_line_starting_with_schedule_is_not_an_annex():
    paragraphs = parse(
        [
            "6.1 Authorized institutions should apply the measures set out in",
            "Schedule 2; in particular the record-keeping requirements.",
            "6.2 Records should be kept for at least five years.",
        ]
    )
    assert numbers(paragraphs) == ["6.1", "6.2"]
    assert "Schedule 2; in particular" in paragraphs[0].text


def test_real_annex_headings_still_restart_numbering():
    for heading, prefix in [
        ("Annex A", "ANNEX-A/"),
        ("ANNEX B – RECORD KEEPING", "ANNEX-B/"),
        ("Appendix 1", "APPENDIX-1/"),
        ("Schedule 2", "SCHEDULE-2/"),
    ]:
        paragraphs = parse(["9.1 Main body paragraph.", heading, "1.1 Annex paragraph text."])
        assert numbers(paragraphs) == ["9.1", f"{prefix}1.1"], heading


# The HKMA guideline is organised in chapters: "Chapter 6 – CUSTOMER DUE DILIGENCE".
def test_chapter_heading_becomes_the_section():
    paragraphs = parse(
        ["Chapter 6 – CUSTOMER DUE DILIGENCE", "6.1 Authorized institutions should apply CDD."],
        margin_notes=True,
    )
    assert paragraphs[0].section == "Chapter 6 – CUSTOMER DUE DILIGENCE"


# The 2025 Notice 626 file appears to show deletions as struck-through text.
def test_struck_through_text_is_removed(tmp_path):
    path = tmp_path / "struck.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont("Helvetica", 11)
    y = 700
    c.drawString(72, y, "6.7 Where the customer is a legal person, the bank shall identify it.")
    width = c.stringWidth("6.7 Where the customer is a legal person, the bank shall identify it.")
    c.setLineWidth(0.8)
    c.line(72 + c.stringWidth("6.7 "), y + 3.5, 72 + width, y + 3.5)  # strike through the text
    c.drawString(72, y - 17, "Deleted with effect from 1 July 2025.")
    # An underline (below the text) marks inserted words and must be kept.
    c.drawString(72, y - 34, "6.8 A bank shall keep records.")
    c.line(72, y - 36, 72 + c.stringWidth("6.8 A bank shall keep records."), y - 36)
    c.showPage()
    c.save()

    doc = parse_pdf(path, "d", "v")
    assert numbers(doc.paragraphs) == ["6.7", "6.8"]
    assert doc.paragraphs[0].text == "Deleted with effect from 1 July 2025."
    assert doc.paragraphs[1].text == "A bank shall keep records."


# The diff printed "paragraph 6. 5" because tokens were re-joined with spaces.
def test_word_diff_keeps_original_spacing():
    old = "as required by paragraph 6.14 - (a) before the bank establishes business relations"
    new = "as required by paragraph 6.14B - (a) before the bank establishes business relations"
    assert word_diff(old, new) == (
        "as required by paragraph [-6.14-] {+6.14B+} - (a) before the bank establishes "
        "business relations"
    )


def test_word_diff_single_letter_change_is_readable():
    assert word_diff("A bank shall perform", "Where revised, a bank shall perform") == (
        "[-A-] {+Where revised, a+} bank shall perform"
    )
