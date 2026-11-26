"""Synthetic regulation PDFs laid out like MAS notices and HKMA guidelines.

The real documents are not committed, so tests build small look-alikes with the same traps:
running headers, page numbers, a contents page, all-caps section headings, wrapped lines,
amendment tags, footnotes in a smaller font, and an annex that restarts numbering.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

BODY = 11
SMALL = 8

Page = list[tuple[str, int]]


def make_pdf(path: Path, pages: list[Page], header: str | None = "MAS Notice 626") -> Path:
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    for number, lines in enumerate(pages, start=1):
        if header:
            c.setFont("Helvetica", BODY)
            c.drawString(72, height - 40, header)
        y = height - 80
        for text, size in lines:
            # "^1" marks a footnote reference, drawn small and raised like a real superscript.
            body, _, sup = text.partition("^")
            c.setFont("Helvetica", size)
            c.drawString(72, y, body)
            if sup:
                c.setFont("Helvetica", SMALL)
                c.drawString(72 + c.stringWidth(body, "Helvetica", size), y + 4, sup)
            y -= size + 6
        c.setFont("Helvetica", BODY)
        c.drawCentredString(width / 2, 30, str(number))
        c.showPage()
    c.save()
    return path


def b(text: str) -> tuple[str, int]:
    return (text, BODY)


def small(text: str) -> tuple[str, int]:
    return (text, SMALL)


CONTENTS: Page = [
    b("CONTENTS"),
    b("1 INTRODUCTION ......................... 3"),
    b("2 DEFINITIONS .......................... 3"),
    b("6 CUSTOMER DUE DILIGENCE ............... 4"),
    b("Annex A ................................ 5"),
]


def notice_v1() -> list[Page]:
    return [
        CONTENTS,
        [
            b("1 INTRODUCTION"),
            b("1.1 This Notice is issued pursuant to section 27B of the Monetary"),
            b("Authority of Singapore Act and applies to all banks in Singapore."),
            b("1.2 This Notice shall take effect on 24 May 2015."),
            b("2 DEFINITIONS"),
            b("2.1 For the purposes of this Notice, money laundering includes the"),
            b("laundering of proceeds of crime.^1"),
            b("[MAS Notice 626 (Amendment) 2022]"),
            small("1 This footnote is printed in a smaller font and must not be parsed."),
        ],
        [
            b("6 CUSTOMER DUE DILIGENCE"),
            b("6.1 A bank shall perform customer due diligence measures when it"),
            b("establishes business relations with any customer."),
            b("6.2 A bank shall screen a customer and its beneficial owners against"),
            b("relevant money laundering information sources."),
            b("6.3 Where the bank has reasonable grounds to suspect money laundering,"),
            b("it shall file a suspicious transaction report with 2.5 per cent of the"),
            b("records retained for audit."),
        ],
        [
            b("Annex A"),
            b("1.1 This annex lists the records a bank shall keep for five years."),
        ],
    ]


def notice_v2() -> list[Page]:
    """v1 with one paragraph modified, one renumbered, one removed and one added."""
    return [
        CONTENTS,
        [
            b("1 INTRODUCTION"),
            b("1.1 This Notice is issued pursuant to section 27B of the Monetary"),
            b("Authority of Singapore Act and applies to all banks in Singapore."),
            b("2 DEFINITIONS"),
            b("2.1 For the purposes of this Notice, money laundering includes the"),
            b("laundering of proceeds of crime and proliferation financing.^1"),
            b("[MAS Notice 626 (Amendment) 2025]"),
            small("1 In this Notice, money laundering includes proliferation financing."),
        ],
        [
            b("6 CUSTOMER DUE DILIGENCE"),
            b("6.1 A bank shall perform customer due diligence measures when it"),
            b("establishes business relations with any customer."),
            b("6.2 A bank shall identify each natural person who acts on behalf of"),
            b("a customer before establishing business relations."),
            b("6.3 A bank shall screen a customer and its beneficial owners against"),
            b("relevant money laundering information sources."),
            b("6.4 Where the bank has reasonable grounds to suspect money laundering,"),
            b("it shall file a suspicious transaction report with 2.5 per cent of the"),
            b("records retained for audit."),
        ],
        [
            b("Annex A"),
            b("1.1 This annex lists the records a bank shall keep for five years."),
        ],
    ]


def hkma_pages() -> list[Page]:
    return [
        [
            b("Chapter 1 - OVERVIEW"),
            b("s.7, AMLO 1.1 This Guideline is published under section 7 of the AMLO."),
            b("s.1, Sch. 1, AMLO 1.2 The term money laundering is defined in section 1"),
            b("of Part 1 of Schedule 1 to the AMLO."),
            b("1.3 Authorized institutions should apply a risk-based approach."),
        ],
        [b("1.4 Senior management should oversee the AML/CFT systems.")],
        [b("1.5 Staff should receive regular training.")],
    ]


@pytest.fixture
def notice_pdfs(tmp_path: Path) -> tuple[Path, Path]:
    return (
        make_pdf(tmp_path / "v1.pdf", notice_v1()),
        make_pdf(tmp_path / "v2.pdf", notice_v2()),
    )


@pytest.fixture
def hkma_pdf(tmp_path: Path) -> Path:
    return make_pdf(tmp_path / "hkma.pdf", hkma_pages(), header="Guideline on AML/CFT")
