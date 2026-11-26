"""Load the list of regulation sources from sources.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path

from .models import SourceDocument

DEFAULT_SOURCES = Path(__file__).resolve().parents[3] / "sources.toml"


def load_sources(path: Path | None = None) -> list[SourceDocument]:
    path = path or DEFAULT_SOURCES
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    docs = []
    for entry in raw.get("document", []):
        entry = dict(entry)
        entry["versions"] = entry.pop("version", [])
        docs.append(SourceDocument.model_validate(entry))
    ids = [d.id for d in docs]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"Duplicate document ids in {path}: {sorted(duplicates)}")
    return docs


def get_source(doc_id: str, path: Path | None = None) -> SourceDocument:
    for doc in load_sources(path):
        if doc.id == doc_id:
            return doc
    raise KeyError(f"No document {doc_id!r} in sources")
