from regtrust.pipeline.diff import diff_versions, word_diff
from regtrust.pipeline.models import ChangeKind, Paragraph, ParsedDocument, Severity
from regtrust.pipeline.parse import parse_pdf
from regtrust.pipeline.quality import check


def by_kind(changes):
    out = {}
    for c in changes:
        out.setdefault(c.kind, []).append(c)
    return out


def test_diff_finds_each_kind_of_change(notice_pdfs):
    v1 = parse_pdf(notice_pdfs[0], "mas-n626", "v1").paragraphs
    v2 = parse_pdf(notice_pdfs[1], "mas-n626", "v2").paragraphs
    kinds = by_kind(diff_versions(v1, v2))

    # v2 inserted a new 6.2, pushing the screening rule to 6.3 and the reporting rule to 6.4.
    assert [c.number for c in kinds[ChangeKind.REMOVED]] == ["1.2"]
    assert [c.number for c in kinds[ChangeKind.ADDED]] == ["6.2"]
    assert [c.number for c in kinds[ChangeKind.MODIFIED]] == ["2.1"]
    renumbered = {(c.old_number, c.number) for c in kinds[ChangeKind.RENUMBERED]}
    assert renumbered == {("6.2", "6.3"), ("6.3", "6.4")}

    definitions = kinds[ChangeKind.MODIFIED][0]
    assert definitions.word_diff.endswith("proceeds of crime {+and proliferation financing+}.")


def test_near_identical_paragraph_under_new_number_is_renumbered():
    def para(number, text):
        return Paragraph(doc_id="d", version="v", number=number, text=text, page=1)

    text = "A bank shall keep records of all transactions for a period of at least five years."
    old = [para("4.1", text)]
    new = [para("4.2", text.replace("at least five", "at least 5"))]
    (change,) = diff_versions(old, new)
    assert change.kind == ChangeKind.RENUMBERED
    assert (change.old_number, change.number) == ("4.1", "4.2")
    assert "[-five-] {+5+}" in change.word_diff


def test_identical_versions_have_no_changes(notice_pdfs):
    v1 = parse_pdf(notice_pdfs[0], "mas-n626", "v1").paragraphs
    assert diff_versions(v1, v1) == []


def test_word_diff_format():
    assert word_diff("keep records for five years", "keep records for seven years") == (
        "keep records for [-five-] {+seven+} years"
    )


def _doc(numbers, texts=None, unassigned=0, sha="abc"):
    texts = texts or ["A bank shall do this thing properly."] * len(numbers)
    paragraphs = [
        Paragraph(doc_id="d", version="v", number=n, text=t, page=1)
        for n, t in zip(numbers, texts, strict=True)
    ]
    return ParsedDocument(
        doc_id="d",
        version="v",
        sha256=sha,
        page_count=1,
        paragraphs=paragraphs,
        unnumbered_text_chars=unassigned,
    )


def test_quality_clean_document_has_no_issues(notice_pdfs):
    assert check(parse_pdf(notice_pdfs[0], "mas-n626", "v1")) == []


def test_quality_empty_parse_is_an_error():
    issues = check(_doc([]))
    assert [(i.check, i.severity) for i in issues] == [("empty_parse", Severity.ERROR)]


def test_quality_duplicate_number_is_an_error():
    issues = check(_doc(["1.1", "1.1"]))
    assert ("duplicate_number", Severity.ERROR) in [(i.check, i.severity) for i in issues]


def test_quality_numbering_gap_is_a_warning():
    issues = check(_doc(["6.1", "6.4"]))
    gap = next(i for i in issues if i.check == "numbering_gap")
    assert gap.severity == Severity.WARNING
    assert gap.message == "Expected 6.2, 6.3 before 6.4"


def test_quality_short_and_deleted_paragraphs():
    issues = check(_doc(["1.1", "1.2"], ["Too short.", "[Deleted by Amendment]"]))
    assert [i.para_id for i in issues if i.check == "short_paragraph"] == ["d:1.1"]


def test_quality_low_coverage_and_same_file():
    issues = check(_doc(["1.1"], unassigned=1000, sha="same"), previous_sha256="same")
    assert {i.check for i in issues} == {"low_coverage", "same_file"}
