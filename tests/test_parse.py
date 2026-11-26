from regtrust.pipeline.parse import Line, parse_lines, parse_pdf


def numbers(doc):
    return [p.number for p in doc.paragraphs]


def test_finds_numbered_paragraphs_and_annex(notice_pdfs):
    doc = parse_pdf(notice_pdfs[0], "mas-n626", "v1")
    assert numbers(doc) == ["1.1", "1.2", "2.1", "6.1", "6.2", "6.3", "ANNEX-A/1.1"]


def test_joins_wrapped_lines(notice_pdfs):
    doc = parse_pdf(notice_pdfs[0], "mas-n626", "v1")
    p = doc.paragraphs[0]
    assert p.text == (
        "This Notice is issued pursuant to section 27B of the Monetary "
        "Authority of Singapore Act and applies to all banks in Singapore."
    )


def test_drops_headers_page_numbers_contents_and_footnotes(notice_pdfs):
    doc = parse_pdf(notice_pdfs[0], "mas-n626", "v1")
    all_text = " ".join(p.text for p in doc.paragraphs)
    assert "MAS Notice 626" not in all_text  # running header
    assert "footnote" not in all_text  # small-font footnote
    assert "....." not in all_text  # contents page
    definitions = next(p for p in doc.paragraphs if p.number == "2.1")
    assert definitions.text.endswith("proceeds of crime.")  # superscript marker removed


def test_records_sections_and_amendment_tags(notice_pdfs):
    doc = parse_pdf(notice_pdfs[0], "mas-n626", "v1")
    p = next(p for p in doc.paragraphs if p.number == "2.1")
    assert p.section == "2 DEFINITIONS"
    assert p.amended_by == ["MAS Notice 626 (Amendment) 2022"]


def test_number_inside_a_wrapped_line_is_not_a_new_paragraph(notice_pdfs):
    doc = parse_pdf(notice_pdfs[0], "mas-n626", "v1")
    p = next(p for p in doc.paragraphs if p.number == "6.3")
    assert "2.5 per cent of the records retained for audit." in p.text


def test_margin_notes(hkma_pdf):
    doc = parse_pdf(hkma_pdf, "hkma", "2023-05", margin_notes=True)
    assert numbers(doc) == ["1.1", "1.2", "1.3", "1.4", "1.5"]
    assert doc.paragraphs[0].margin_note == "s.7, AMLO"
    assert doc.paragraphs[1].margin_note == "s.1, Sch. 1, AMLO"
    assert doc.paragraphs[1].text.endswith("of Part 1 of Schedule 1 to the AMLO.")
    assert doc.paragraphs[2].margin_note is None


def test_paragraph_id_is_stable_across_versions(notice_pdfs):
    v1 = parse_pdf(notice_pdfs[0], "mas-n626", "v1")
    v2 = parse_pdf(notice_pdfs[1], "mas-n626", "v2")
    assert v1.paragraphs[0].para_id == v2.paragraphs[0].para_id == "mas-n626:1.1"


def test_hyphenated_line_break_is_joined():
    lines = [Line("3.1 A bank shall main-", 1), Line("tain records.", 1)]
    paragraphs, _ = parse_lines(lines, "d", "v")
    assert paragraphs[0].text == "A bank shall maintain records."


def test_text_before_first_paragraph_is_counted_not_lost():
    lines = [Line("NOTICE TO BANKS", 1), Line("1.1 First paragraph.", 1)]
    paragraphs, unassigned = parse_lines(lines, "d", "v")
    assert [p.number for p in paragraphs] == ["1.1"]
    assert unassigned == len("NOTICE TO BANKS")
