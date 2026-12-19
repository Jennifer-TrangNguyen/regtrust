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


def _bench_root(args: argparse.Namespace) -> Path:
    from .gapbench.cases import DEFAULT_ROOT

    return Path(args.bench) if args.bench else DEFAULT_ROOT


def _prepared(args: argparse.Namespace, case_id: str, store: Store):
    from .gapbench.cases import list_cases, load_case, prepare

    root = _bench_root(args)
    if case_id not in list_cases(root):
        sys.exit(f"No GapBench case {case_id!r}. Known: {', '.join(list_cases(root))}")
    try:
        return prepare(load_case(case_id, root), store)
    except ValueError as e:
        sys.exit(f"{case_id}: {e}")


def cmd_bench_list(args: argparse.Namespace) -> int:
    from .gapbench.cases import list_cases, load_case

    for case_id in list_cases(_bench_root(args)):
        loaded = load_case(case_id, _bench_root(args))
        print(f"{case_id:<20} {loaded.case.mode.value:<12} {loaded.case.description}")
    return 0


def cmd_bench_verify(args: argparse.Namespace) -> int:
    from .gapbench.cases import list_cases
    from .gapbench.verify import verify

    failed = False
    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        for case_id in args.case or list_cases(_bench_root(args)):
            errors = verify(_prepared(args, case_id, store))
            failed |= bool(errors)
            print(f"{'ok   ' if not errors else 'FAIL '} {case_id}")
            for e in errors:
                print(f"      {e}")
    return 1 if failed else 0


def cmd_bench_score(args: argparse.Namespace) -> int:
    from .gapbench.schema import RunOutput
    from .gapbench.score import format_report, load_thresholds, score

    run = RunOutput.model_validate_json(Path(args.run).read_text(encoding="utf-8"))
    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        report = score(run, _prepared(args, args.case, store), load_thresholds(_bench_root(args)))
    print(format_report(report))
    if args.json:
        Path(args.json).write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return 0 if report.passed else 1


def cmd_bench_baseline(args: argparse.Namespace) -> int:
    from .gapbench.baselines import all_covered_run, oracle_run

    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        prepared = _prepared(args, args.case, store)
        run = (oracle_run if args.kind == "oracle" else all_covered_run)(prepared)
    text = run.model_dump_json(indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text)
    return 0


def cmd_bench_schema(args: argparse.Namespace) -> int:
    import json

    from .gapbench.schema import RunOutput

    print(json.dumps(RunOutput.model_json_schema(), indent=2))
    return 0


def cmd_agent_run(args: argparse.Namespace) -> int:
    from .agent.config import DEFAULT_CONFIG, load_config
    from .agent.runner import ModeDisabled, load_core, run_case
    from .gapbench.score import format_report

    config = load_config(Path(args.config) if args.config else DEFAULT_CONFIG)
    core = load_core(args.core)
    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        try:
            result = run_case(
                args.case,
                core,
                store=store,
                config=config,
                bench_root=_bench_root(args),
                out_dir=Path(args.out),
                trigger=args.trigger,
            )
        except ModeDisabled as e:
            sys.exit(str(e))
        except NotImplementedError as e:
            sys.exit(f"Not written yet: {e}")
    print(format_report(result.report))
    print(f"\nrun file:   {result.run_path}\ntranscript: {result.transcript_path}")
    return 0 if result.report.passed else 1


def cmd_agent_tools(args: argparse.Namespace) -> int:
    import json

    from .agent.recorder import RunRecorder
    from .agent.tools import ToolBox
    from .agent.workspace import Workspace
    from .gapbench.cases import load_case, prepare

    with Store(_data_dir(args) / "regtrust.duckdb") as store:
        ws = Workspace.from_prepared(prepare(load_case(args.case, _bench_root(args)), store))
    rec = RunRecorder(
        case_id=args.case,
        mode=ws.mode,
        model="-",
        prompt_version="-",
        rubric_version=None,
        trigger="inspect",
    )
    print(json.dumps(ToolBox(ws, rec).specs(), indent=2))
    return 0


def _reviews(args: argparse.Namespace):
    from .review.log import ReviewLog

    return ReviewLog(_data_dir(args) / "reviews.duckdb")


def cmd_review_queue(args: argparse.Namespace) -> int:
    from .review.log import load_run

    run = load_run(args.run)
    with _reviews(args) as log:
        items = log.queue(run)
    pending = sum(1 for q in items if q.decision.value == "pending")
    print(f"Run {run.run_id}: {len(items)} findings, {pending} awaiting a decision")
    for q in items:
        f = q.finding
        who = f" by {q.reviewer}" if q.reviewer else ""
        print(
            f"  [{q.decision.value:8}{who}] tier {q.tier} {q.risk.value} "
            f"{f.status.value:14} {f.requirement_id}  {f.finding_id}"
        )
        print(f"      {f.reason}")
    return 0


def cmd_review_decide(args: argparse.Namespace) -> int:
    from .review.log import load_run

    run = load_run(args.run)
    with _reviews(args) as log:
        try:
            log.decide(
                run,
                args.finding,
                args.decision,
                args.by,
                status=args.status,
                reason=args.reason,
                note=args.note,
            )
        except ValueError as e:
            print(f"refused: {e}")
            return 1
    print(f"ok    {args.finding}: {args.decision} by {args.by}")
    return 0


def cmd_report_export(args: argparse.Namespace) -> int:
    import csv

    from .reporting.data import build
    from .review.log import load_run

    run = load_run(args.run)
    with Store(_data_dir(args) / "regtrust.duckdb") as store, _reviews(args) as log:
        data = build(run, log, store, with_benchmark=False)
    with open(args.output, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "finding_id",
                "requirement_id",
                "regulation_part",
                "policy_area",
                "status",
                "risk",
                "tier",
                "reviewer",
                "edited",
                "reason",
            ]
        )
        for r in data.rows:
            w.writerow(
                [
                    r.finding_id,
                    r.requirement_id,
                    r.regulation_part,
                    r.policy_area,
                    r.status.value,
                    r.risk.value,
                    r.tier,
                    r.reviewer,
                    r.edited,
                    r.reason,
                ]
            )
    print(
        f"ok    {len(data.rows)} approved findings -> {args.output} "
        f"({data.trust.pending} pending and {data.trust.rejected} rejected left out)"
    )
    return 0


def cmd_report_app(args: argparse.Namespace) -> int:
    import subprocess

    app = Path(__file__).parent / "reporting" / "app.py"
    extra = ["--demo"] if args.demo else ["--run", args.run]
    if not args.demo and not args.run:
        print("give --run runs/<run>.json, or --demo")
        return 1
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app),
        "--",
        *extra,
        "--data",
        str(_data_dir(args)),
    ]
    return subprocess.call(cmd)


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

    bench = sub.add_parser("bench", help="GapBench: verify cases and score Layer 1 runs")
    bench.add_argument("--bench", help="benchmark folder (default: ./gapbench)")
    bsub = bench.add_subparsers(dest="bench_command", required=True)
    bsub.add_parser("list", help="list the cases").set_defaults(func=cmd_bench_list)
    p = bsub.add_parser("verify", help="check cases and answer keys against the store")
    p.add_argument("case", nargs="*", help="case ids (default: all)")
    p.set_defaults(func=cmd_bench_verify)
    p = bsub.add_parser("score", help="score a run file against a case")
    p.add_argument("case")
    p.add_argument("run", help="run output JSON written by Layer 1")
    p.add_argument("--json", help="also write the report as JSON to this file")
    p.set_defaults(func=cmd_bench_score)
    p = bsub.add_parser("baseline", help="write a reference run (harness self-test)")
    p.add_argument("case")
    p.add_argument("kind", choices=["oracle", "all-covered"])
    p.add_argument("-o", "--output", help="file to write (default: print)")
    p.set_defaults(func=cmd_bench_baseline)
    bsub.add_parser("schema", help="print the run output JSON Schema").set_defaults(
        func=cmd_bench_schema
    )

    agent = sub.add_parser("agent", help="Layer 1 agent: run a core on a GapBench case")
    agent.add_argument("--bench", help="benchmark folder (default: ./gapbench)")
    asub = agent.add_subparsers(dest="agent_command", required=True)
    p = asub.add_parser("run", help="run a core on a case, save the run and score it")
    p.add_argument("case")
    p.add_argument(
        "--core",
        default="regtrust.agent.core:run_agent",
        help="'demo', or module:function (default: the agent core)",
    )
    p.add_argument("--out", default="runs", help="folder for run files (default: ./runs)")
    p.add_argument("--config", help="agent settings (default: ./agent.toml)")
    p.add_argument("--trigger", default="gapbench", help="who or what started the run")
    p.set_defaults(func=cmd_agent_run)
    p = asub.add_parser("tools", help="print the tool definitions the model sees for a case")
    p.add_argument("case")
    p.set_defaults(func=cmd_agent_tools)

    review = sub.add_parser("review", help="human review of Layer 1 findings (G-013)")
    rsub = review.add_subparsers(dest="review_command", required=True)
    p = rsub.add_parser("queue", help="list a run's findings in review order, with decisions")
    p.add_argument("run", help="run output JSON")
    p.set_defaults(func=cmd_review_queue)
    p = rsub.add_parser("decide", help="record your decision on one finding")
    p.add_argument("run", help="run output JSON")
    p.add_argument("finding", help="finding id, from `review queue`")
    p.add_argument("decision", choices=["approved", "edited", "rejected"])
    p.add_argument("--by", required=True, help="your name: the person making the decision")
    p.add_argument(
        "--status",
        choices=["covered", "partly-covered", "missing"],
        help="edited only: the corrected status",
    )
    p.add_argument("--reason", help="edited only: the corrected reason")
    p.add_argument("--note", help="why (required for a rejection)")
    p.set_defaults(func=cmd_review_decide)

    report = sub.add_parser("report", help="reports and dashboards from approved findings")
    psub = report.add_subparsers(dest="report_command", required=True)
    p = psub.add_parser("app", help="open the dashboard (needs the 'dashboard' extra)")
    p.add_argument("--run", help="run output JSON")
    p.add_argument("--demo", action="store_true", help="demo data, clearly marked")
    p.set_defaults(func=cmd_report_app)
    p = psub.add_parser("export", help="approved findings as CSV (for Power BI or Excel)")
    p.add_argument("run", help="run output JSON")
    p.add_argument("-o", "--output", default="approved-findings.csv")
    p.set_defaults(func=cmd_report_export)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
