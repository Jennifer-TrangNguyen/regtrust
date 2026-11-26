"""Versioned storage of regulations in a single DuckDB file.

Every version of every document is kept. Saving a version again replaces only that version,
so re-running the pipeline is safe.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from .models import (
    ChangeKind,
    Paragraph,
    ParagraphChange,
    ParsedDocument,
    SourceDocument,
    SourceVersion,
    VersionStatus,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id VARCHAR PRIMARY KEY,
    title VARCHAR NOT NULL,
    jurisdiction VARCHAR NOT NULL,
    regulator VARCHAR NOT NULL,
    topic VARCHAR NOT NULL,
    page VARCHAR
);
CREATE TABLE IF NOT EXISTS versions (
    doc_id VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    url VARCHAR,
    sha256 VARCHAR NOT NULL,
    page_count INTEGER,
    paragraph_count INTEGER,
    ingested_at TIMESTAMP NOT NULL,
    PRIMARY KEY (doc_id, version)
);
CREATE TABLE IF NOT EXISTS paragraphs (
    doc_id VARCHAR NOT NULL,
    version VARCHAR NOT NULL,
    number VARCHAR NOT NULL,
    seq INTEGER NOT NULL,
    section VARCHAR,
    text VARCHAR NOT NULL,
    text_hash VARCHAR NOT NULL,
    amended_by VARCHAR[],
    margin_note VARCHAR,
    page INTEGER,
    PRIMARY KEY (doc_id, version, number)
);
CREATE TABLE IF NOT EXISTS changes (
    doc_id VARCHAR NOT NULL,
    from_version VARCHAR NOT NULL,
    to_version VARCHAR NOT NULL,
    number VARCHAR NOT NULL,
    old_number VARCHAR,
    kind VARCHAR NOT NULL,
    similarity DOUBLE,
    word_diff VARCHAR
);
"""


class Store:
    def __init__(self, path: Path | str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(str(path))
        self.con.execute(SCHEMA)

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ---- writes -------------------------------------------------------------------------

    def upsert_document(self, doc: SourceDocument) -> None:
        self.con.execute("DELETE FROM documents WHERE doc_id = ?", [doc.id])
        self.con.execute(
            "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?)",
            [doc.id, doc.title, doc.jurisdiction, doc.regulator, doc.topic, doc.page],
        )

    def save_version(self, parsed: ParsedDocument, source: SourceVersion) -> None:
        key = [parsed.doc_id, parsed.version]
        self.con.execute("BEGIN")
        try:
            self.con.execute("DELETE FROM paragraphs WHERE doc_id = ? AND version = ?", key)
            self.con.execute("DELETE FROM versions WHERE doc_id = ? AND version = ?", key)
            self.con.execute(
                "INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    parsed.doc_id,
                    parsed.version,
                    source.status.value,
                    source.url,
                    parsed.sha256,
                    parsed.page_count,
                    len(parsed.paragraphs),
                    datetime.now(UTC).replace(tzinfo=None),
                ],
            )
            self.con.executemany(
                "INSERT INTO paragraphs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    [
                        p.doc_id,
                        p.version,
                        p.number,
                        i,
                        p.section,
                        p.text,
                        p.text_hash,
                        p.amended_by,
                        p.margin_note,
                        p.page,
                    ]
                    for i, p in enumerate(parsed.paragraphs)
                ],
            )
            self.con.execute("COMMIT")
        except Exception:
            self.con.execute("ROLLBACK")
            raise

    def save_changes(
        self, doc_id: str, from_version: str, to_version: str, changes: list[ParagraphChange]
    ) -> None:
        key = [doc_id, from_version, to_version]
        self.con.execute(
            "DELETE FROM changes WHERE doc_id = ? AND from_version = ? AND to_version = ?", key
        )
        if changes:
            self.con.executemany(
                "INSERT INTO changes VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    [*key, c.number, c.old_number, c.kind.value, c.similarity, c.word_diff]
                    for c in changes
                ],
            )

    # ---- reads --------------------------------------------------------------------------

    def paragraphs(self, doc_id: str, version: str) -> list[Paragraph]:
        rows = self.con.execute(
            """SELECT doc_id, version, number, section, text, amended_by, margin_note, page
               FROM paragraphs WHERE doc_id = ? AND version = ? ORDER BY seq""",
            [doc_id, version],
        ).fetchall()
        return [
            Paragraph(
                doc_id=r[0],
                version=r[1],
                number=r[2],
                section=r[3],
                text=r[4],
                amended_by=list(r[5] or []),
                margin_note=r[6],
                page=r[7],
            )
            for r in rows
        ]

    def paragraph(self, doc_id: str, version: str, number: str) -> Paragraph | None:
        for p in self.paragraphs(doc_id, version):
            if p.number == number:
                return p
        return None

    def versions(self, doc_id: str) -> list[tuple[str, VersionStatus, str]]:
        """(version, status, sha256), oldest first."""
        rows = self.con.execute(
            "SELECT version, status, sha256 FROM versions WHERE doc_id = ? ORDER BY version",
            [doc_id],
        ).fetchall()
        return [(r[0], VersionStatus(r[1]), r[2]) for r in rows]

    def in_force_version(self, doc_id: str) -> str | None:
        in_force = [v for v, status, _ in self.versions(doc_id) if status == VersionStatus.IN_FORCE]
        return in_force[-1] if in_force else None

    def changes(self, doc_id: str, from_version: str, to_version: str) -> list[ParagraphChange]:
        rows = self.con.execute(
            """SELECT number, old_number, kind, similarity, word_diff FROM changes
               WHERE doc_id = ? AND from_version = ? AND to_version = ?""",
            [doc_id, from_version, to_version],
        ).fetchall()
        return [
            ParagraphChange(
                para_id=f"{doc_id}:{r[0]}",
                number=r[0],
                old_number=r[1],
                kind=ChangeKind(r[2]),
                similarity=r[3],
                word_diff=r[4],
            )
            for r in rows
        ]
