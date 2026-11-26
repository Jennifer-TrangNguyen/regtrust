"""Command line: `regtrust run` fetches, parses, checks, stores and diffs every source."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path

from .pipeline import Store, diff_document, fetch_version, ingest_document
from .pipeline.fetch import import_file
from .pipeline.models import ChangeKind
from .pipeline.sources import load_sources


def _data_dir(args: argparse.Namespace) -> Path:
    return Path(args.data or os.environ.get("REGTRUST_DATA", "data"))


def _selected(args: argparse.Namespace):
    docs = load_sources(Path(args.sources) if args.sources else None)
    if args.doc:
        docs = [d for d in docs if d.id == args.doc]
        if not docs:
            sys.exit(f"No document {args.doc!r} in sources")
    return docs


def cmd_fetch(args: argparse.Namespace) -> int:
    failures = 0
    for doc in _selected(args):
        for version in doc.versions:
            try:
                path = fetch_version(doc, version, _data_dir(args), force=args.force)
                print(f"ok    {doc.id} {version.label} -> {path}")
            except RuntimeError as e:
                failures += 1
                print(f"FAIL  {e}", file=sys.stderr)
    return 1 if failures else 0


def cmd_import(args: argparse.Namespace) -> int:
    docs = load_sources(Path(args.sources) if args.sources else None)
    doc = next((d for d in docs if d.id == args.doc_id), None)
    if doc is None:
        sys.exit(f"No document {args.doc_id!r} in sources. Known: {', '.join(d.id for d in docs)}")
    try:
        version = doc.version(args.version)
    except KeyError:
        labels = ", ".join(v.label for v in doc.versions)
        sys.exit(f"{doc.id} has no version {args.version!r}. Known: {labels}")
    try:
        path = import_file(doc, version, Path(args.file), _data_dir(args))
    except (FileNotFoundError, ValueError) as e:
        sys.exit(str(e))
    print(f"ok    {doc.id} {version.label} <- {args.file}")
    print(f"      saved as {path}; next: regtrust ingest")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    data = _data_dir(args)
    failed = False
    with Store(data / "regtrust.duckdb") as store:
        for doc in _selected(args):
            for r in ingest_document(doc, store, data):
                if r.error:
                    failed = True
                    print(f"FAIL  {r.doc_id} {r.version}: {r.error}", file=sys.stderr)
                    continue
                assert r.parsed is not None
                status = "ok   " if r.stored else "BLOCK"
                failed |= not r.stored
                print(
                    f"{status} {r.doc_id} {r.version}: {len(r.parsed.paragraphs)} paragraphs, "
                    f"{r.parsed.page_count} pages"
                )
                for issue in r.issues:
                    print(f"      {issue.severity.value:<7} {issue.check}: {issue.message}")
    return 1 if failed else 0


def cmd_diff(args: argparse.Namespace) -> int:
    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        for doc in _selected(args):
            for (old, new), changes in diff_document(doc.id, store).items():
                kinds = Counter(c.kind for c in changes)
                summary = ", ".join(f"{kinds[k]} {k.value}" for k in ChangeKind if kinds[k])
                print(f"{doc.id} {old} -> {new}: {summary or 'no changes'}")
                for c in changes[: args.show]:
                    moved = f" (was {c.old_number})" if c.old_number else ""
                    print(f"  {c.kind.value:<10} {c.number}{moved}")
                    if c.word_diff and args.verbose:
                        print(f"             {c.word_diff[:400]}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        version = args.version or store.in_force_version(args.doc_id)
        if version is None:
            sys.exit(f"No stored version of {args.doc_id}")
        p = store.paragraph(args.doc_id, version, args.number)
        if p is None:
            sys.exit(f"{args.doc_id} {version} has no paragraph {args.number}")
        print(f"{p.para_id} ({version}, page {p.page}) {p.section or ''}".rstrip())
        print(p.text)
        for tag in p.amended_by:
            print(f"[{tag}]")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    code = cmd_fetch(args)
    code |= cmd_ingest(args)
    cmd_diff(args)
    return code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="regtrust", description=__doc__)
    parser.add_argument("--data", help="data folder (default: ./data or $REGTRUST_DATA)")
    parser.add_argument("--sources", help="sources file (default: sources.toml)")
    sub = parser.add_subparsers(dest="command", required=True)

    def with_doc(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
        p.add_argument("--doc", help="only this document id")
        return p

    p = with_doc(sub.add_parser("fetch", help="download every source version"))
    p.add_argument("--force", action="store_true", help="download again even if present")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("import", help="add a PDF you downloaded in your browser")
    p.add_argument("doc_id", help="document id from sources.toml, e.g. mas-n626")
    p.add_argument("version", help="version label from sources.toml, e.g. 2025-06-30")
    p.add_argument("file", help="path to the downloaded PDF")
    p.set_defaults(func=cmd_import)

    with_doc(
        sub.add_parser("ingest", help="parse, check and store downloaded versions")
    ).set_defaults(func=cmd_ingest)

    p = with_doc(sub.add_parser("diff", help="compare consecutive stored versions"))
    p.add_argument("--show", type=int, default=15, help="changes to list per pair")
    p.add_argument("-v", "--verbose", action="store_true", help="print word diffs")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("show", help="print one paragraph")
    p.add_argument("doc_id")
    p.add_argument("number")
    p.add_argument("--version", help="default: the version in force")
    p.set_defaults(func=cmd_show)

    p = with_doc(sub.add_parser("run", help="fetch, ingest and diff in one go"))
    p.add_argument("--force", action="store_true")
    p.add_argument("--show", type=int, default=15)
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
