"""Download regulation PDFs to data/raw/, once per version."""

from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path

import httpx

from .models import SourceDocument, SourceVersion

USER_AGENT = "RegTrust/0.1 (open-source research project)"
TIMEOUT = httpx.Timeout(60.0, connect=15.0)


def raw_path(data_dir: Path, doc_id: str, version: str) -> Path:
    return data_dir / "raw" / doc_id / f"{version}.pdf"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


BLOCKED_HINT = (
    "Some regulator websites block automated downloads. Open the link in your browser, save the "
    "PDF, then run: regtrust import {doc} {version} <path-to-pdf>"
)


def import_file(doc: SourceDocument, version: SourceVersion, source: Path, data_dir: Path) -> Path:
    """Copy a PDF downloaded by hand into data/raw/ under the name the pipeline expects."""
    if not source.is_file():
        raise FileNotFoundError(f"No file at {source}")
    with open(source, "rb") as f:
        if f.read(4) != b"%PDF":
            raise ValueError(f"{source} is not a PDF (did the browser save a web page instead?)")
    target = raw_path(data_dir, doc.id, version.label)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return target


def fetch_version(
    doc: SourceDocument,
    version: SourceVersion,
    data_dir: Path,
    *,
    force: bool = False,
    client: httpx.Client | None = None,
    retries: int = 2,
) -> Path:
    """Download one version unless it is already on disk. Returns the local path."""
    target = raw_path(data_dir, doc.id, version.label)
    if target.exists() and not force:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)

    own_client = client is None
    client = client or httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=True
    )
    try:
        last_error: Exception | None = None
        for attempt in range(retries + 1):
            try:
                response = client.get(version.url)
                response.raise_for_status()
                if not response.content.startswith(b"%PDF"):
                    raise ValueError(
                        f"{version.url} did not return a PDF "
                        f"(content-type {response.headers.get('content-type')!r})"
                    )
                tmp = target.with_suffix(".part")
                tmp.write_bytes(response.content)
                tmp.replace(target)
                return target
            except (httpx.HTTPError, ValueError) as e:
                last_error = e
                if attempt < retries:
                    time.sleep(2 * (attempt + 1))
        hint = BLOCKED_HINT.format(doc=doc.id, version=version.label)
        raise RuntimeError(
            f"Could not fetch {doc.id} {version.label}: {last_error}\n      {hint}"
        ) from last_error
    finally:
        if own_client:
            client.close()
