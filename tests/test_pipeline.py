import shutil
from pathlib import Path

import httpx
import pytest

from regtrust.cli import main
from regtrust.pipeline import Store, diff_document, fetch_version, ingest_document
from regtrust.pipeline.fetch import raw_path
from regtrust.pipeline.models import (
    ChangeKind,
    SourceDocument,
    SourceVersion,
    VersionStatus,
)
from regtrust.pipeline.sources import load_sources

ROOT = Path(__file__).resolve().parents[1]


def source() -> SourceDocument:
    return SourceDocument(
        id="mas-n626",
        title="MAS Notice 626",
        jurisdiction="SG",
        regulator="MAS",
        topic="aml-cft",
        page="https://example.org",
        versions=[
            SourceVersion(
                label="2022-03-01", status=VersionStatus.SUPERSEDED, url="https://example.org/a.pdf"
            ),
            SourceVersion(
                label="2025-06-30", status=VersionStatus.IN_FORCE, url="https://example.org/b.pdf"
            ),
        ],
    )


@pytest.fixture
def data_dir(tmp_path, notice_pdfs):
    data = tmp_path / "data"
    for pdf, label in zip(notice_pdfs, ["2022-03-01", "2025-06-30"], strict=True):
        target = raw_path(data, "mas-n626", label)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(pdf, target)
    return data


def test_sources_file_loads():
    docs = load_sources(ROOT / "sources.toml")
    assert {d.id for d in docs} >= {"mas-n626", "mas-airm", "hkma-amlcft-ai"}
    n626 = next(d for d in docs if d.id == "mas-n626")
    assert [v.status for v in n626.versions] == [
        VersionStatus.SUPERSEDED,
        VersionStatus.SUPERSEDED,
        VersionStatus.IN_FORCE,
    ]


def test_ingest_store_and_diff(data_dir):
    with Store() as store:
        results = ingest_document(source(), store, data_dir)
        assert all(r.stored for r in results)
        assert [v for v, _, _ in store.versions("mas-n626")] == ["2022-03-01", "2025-06-30"]
        assert store.in_force_version("mas-n626") == "2025-06-30"

        old = store.paragraph("mas-n626", "2022-03-01", "6.2")
        new = store.paragraph("mas-n626", "2025-06-30", "6.2")
        assert "screen" in old.text and "identify each natural person" in new.text

        changes = diff_document("mas-n626", store)[("2022-03-01", "2025-06-30")]
        stored = store.changes("mas-n626", "2022-03-01", "2025-06-30")
        assert len(stored) == len(changes)
        assert ChangeKind.RENUMBERED in {c.kind for c in stored}


def test_ingesting_twice_replaces_not_duplicates(data_dir):
    with Store() as store:
        ingest_document(source(), store, data_dir)
        ingest_document(source(), store, data_dir)
        assert len(store.paragraphs("mas-n626", "2025-06-30")) == 7


def test_missing_download_is_reported(tmp_path):
    with Store() as store:
        results = ingest_document(source(), store, tmp_path)
    assert all(r.error and "Not downloaded" in r.error for r in results)


def test_fetch_saves_pdf_and_skips_existing(tmp_path):
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(200, content=b"%PDF-1.4 fake")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    doc = source()
    path = fetch_version(doc, doc.versions[0], tmp_path, client=client)
    assert path.read_bytes() == b"%PDF-1.4 fake"
    fetch_version(doc, doc.versions[0], tmp_path, client=client)
    assert len(calls) == 1


def test_fetch_rejects_html_error_pages(tmp_path):
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, content=b"<html>blocked</html>")
        )
    )
    doc = source()
    with pytest.raises(RuntimeError, match="did not return a PDF"):
        fetch_version(doc, doc.versions[0], tmp_path, client=client, retries=0)
    assert not raw_path(tmp_path, doc.id, doc.versions[0].label).exists()


def test_cli_ingest_diff_show(data_dir, tmp_path, capsys):
    sources = tmp_path / "sources.toml"
    sources.write_text(
        """
[[document]]
id = "mas-n626"
title = "MAS Notice 626"
jurisdiction = "SG"
regulator = "MAS"
topic = "aml-cft"
page = "https://example.org"
  [[document.version]]
  label = "2022-03-01"
  status = "superseded"
  url = "https://example.org/a.pdf"
  [[document.version]]
  label = "2025-06-30"
  status = "in-force"
  url = "https://example.org/b.pdf"
"""
    )
    base = ["--data", str(data_dir), "--sources", str(sources)]
    assert main([*base, "ingest"]) == 0
    assert main([*base, "diff"]) == 0
    assert main([*base, "show", "mas-n626", "2.1"]) == 0
    out = capsys.readouterr().out
    assert "ok    mas-n626 2025-06-30: 7 paragraphs" in out
    assert "1 added, 1 removed, 1 modified, 2 renumbered" in out
    assert "proliferation financing" in out


def test_fetch_failure_explains_manual_download(tmp_path):
    client = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"<html>check</html>"))
    )
    doc = source()
    with pytest.raises(RuntimeError, match="regtrust import mas-n626 2022-03-01"):
        fetch_version(doc, doc.versions[0], tmp_path, client=client, retries=0)


def test_cli_import_copies_pdf_into_place(tmp_path, notice_pdfs, capsys):
    data = tmp_path / "data"
    base = ["--data", str(data), "--sources", str(ROOT / "sources.toml")]
    assert main([*base, "import", "mas-n626", "2025-06-30", str(notice_pdfs[1])]) == 0
    assert raw_path(data, "mas-n626", "2025-06-30").read_bytes() == notice_pdfs[1].read_bytes()
    assert "saved as" in capsys.readouterr().out


def test_cli_import_rejects_non_pdf_and_unknown_version(tmp_path):
    page = tmp_path / "page.pdf"
    page.write_text("<html>not a pdf</html>")
    base = ["--data", str(tmp_path / "data"), "--sources", str(ROOT / "sources.toml")]
    with pytest.raises(SystemExit, match="not a PDF"):
        main([*base, "import", "mas-n626", "2025-06-30", str(page)])
    with pytest.raises(SystemExit, match="Known: 2022-03-01, 2024-03-28, 2025-06-30"):
        main([*base, "import", "mas-n626", "1999-01-01", str(page)])
