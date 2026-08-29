from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

from skilgraph import __version__
from skilgraph.adapters import ADAPTERS, sync_all
from skilgraph.create import create_skill, init_repo
from skilgraph.doctor import apply_safe_fixes, diagnose_repo, format_doctor_report
from skilgraph.graph.build import build_skill_graph, rebuild_if_stale
from skilgraph.graph.explain import explain_node, format_explain_result
from skilgraph.graph.export_html import export_graph_html
from skilgraph.graph.path import format_path_result, shortest_path
from skilgraph.graph.query import format_query_result, query_graph
from skilgraph.improve import format_improve_plan, format_review, improve_skill, review_skill
from skilgraph.issues import ISSUE_TYPES, WRAPPERS, list_issues, log_issue, resolve_issue
from skilgraph.paths import find_repo_root
from skilgraph.registry import list_skills, sync_registry_from_disk
from skilgraph.trace import (
    METHODS,
    OUTCOMES,
    format_impact_report,
    list_traces,
    record_use,
    summarize_impact,
)
from skilgraph.validation import format_validation_report, skill_stats, validate_repo


def _root(path: str | None) -> Path:
    return find_repo_root(Path(path) if path else None)


def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.path).resolve()
    target.mkdir(parents=True, exist_ok=True)
    init_repo(target)
    print(f"Initialized SkilGraph at {target}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    root = _root(args.root)
    sync_registry_from_disk(root)
    skills = list_skills(root)
    if args.json:
        payload = skills
        if args.verbose:
            payload = [{**entry, "stats": skill_stats(root, entry["name"])} for entry in skills]
        print(json.dumps(payload, indent=2))
        return 0
    if not skills:
        print("No skills registered.")
        return 0

    if args.verbose:
        print(
            f"{'SKILL':<16} {'VERSION':<8} {'STATUS':<10} {'LINES':<6} {'REFS':<5} {'ISSUES':<7} DESCRIPTION"
        )
        print("-" * 90)
        for entry in skills:
            stats = skill_stats(root, entry["name"])
            print(
                f"{entry['name']:<16} "
                f"v{entry['version']:<7} "
                f"{entry.get('status', 'active'):<10} "
                f"{stats['skill_md_lines']:<6} "
                f"{stats['reference_count']:<5} "
                f"{stats['open_issues']:<7} "
                f"{entry['description'][:40]}"
            )
        return 0

    for entry in skills:
        status = entry.get("status", "active")
        issues = entry.get("open_issues", 0)
        print(f"{entry['name']} v{entry['version']} [{status}] ({issues} open issues)")
        print(f"  {entry['description'][:120]}")
    return 0


def cmd_create(args: argparse.Namespace) -> int:
    root = _root(args.root)
    target = create_skill(root, args.name, args.description, tags=args.tags or [])
    print(f"Created skill at {target}")
    print("Next: edit SKILL.md, add references/, then run `skilgraph sync --target all`")
    return 0


def cmd_log(args: argparse.Namespace) -> int:
    root = _root(args.root)
    issue = log_issue(
        root,
        args.skill,
        args.type,
        args.summary,
        detail=args.detail,
        wrapper=args.wrapper,
        request=args.request,
        step=args.step,
        expected=args.expected,
        actual=args.actual,
    )
    print(f"Logged {issue['id']} for {args.skill}")
    return 0


def cmd_use(args: argparse.Namespace) -> int:
    root = _root(args.root)
    result = record_use(
        root,
        args.skill,
        target=args.target,
        reference=args.reference,
        outcome=args.outcome,
        summary=args.summary,
        method=args.method,
        query_budget=args.budget,
        files_loaded=args.files_loaded,
        tokens_saved=args.tokens_saved,
        wrapper=args.wrapper,
    )
    if result.get("id"):
        print(f"Recorded {result['id']} for {args.skill}")
        if result.get("target"):
            print(f"  Target: {result['target']}")
        if result.get("outcome"):
            print(f"  Outcome: {result['outcome']}")
    else:
        print(f"Recorded invocation for {args.skill}")
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    root = _root(args.root)
    traces = list_traces(root, skill=args.skill, target=args.target, outcome=args.outcome)
    summary = summarize_impact(traces)
    if args.json:
        print(json.dumps({"summary": summary, "traces": traces}, indent=2))
    else:
        print(format_impact_report(root, traces, summary))
    return 0


def cmd_issues(args: argparse.Namespace) -> int:
    root = _root(args.root)
    issues = list_issues(root, args.skill, status=args.status)
    if args.json:
        print(json.dumps(issues, indent=2))
        return 0
    if not issues:
        print(f"No issues for {args.skill}.")
        return 0
    for issue in issues:
        print(f"{issue['id']} [{issue['status']}] ({issue['type']}) {issue['summary']}")
    return 0


def cmd_resolve(args: argparse.Namespace) -> int:
    root = _root(args.root)
    issue = resolve_issue(
        root,
        args.skill,
        args.issue_id,
        action=args.action,
        notes=args.notes,
        target_version=args.target_version,
    )
    print(f"Resolved {issue['id']}")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    root = _root(args.root)
    report = review_skill(root, args.skill)
    print(format_review(report))
    return 0


def cmd_improve(args: argparse.Namespace) -> int:
    root = _root(args.root)
    plan = improve_skill(root, args.skill, apply=args.apply)
    print(format_improve_plan(plan))
    if args.apply and plan["from_version"] != plan["to_version"]:
        print(f"\nApplied version bump to v{plan['to_version']}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    root = _root(args.root)
    rebuild_if_stale(root)
    targets = None if args.target == "all" else [args.target]
    synced = sync_all(root, targets=targets, scope=args.scope)
    symlink_count = sum(1 for _, mode in synced if mode == "symlink")
    copy_count = sum(1 for _, mode in synced if mode == "copy")
    for path, mode in synced:
        print(f"Synced ({mode}) -> {path}")
    print(
        f"Done. {len(synced)} target(s): {symlink_count} symlink(s), {copy_count} copy fallback(s)."
    )
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    root = _root(args.root)
    sync_registry_from_disk(root)
    report = validate_repo(root)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": report.ok,
                    "errors": [f.__dict__ for f in report.errors],
                    "warnings": [f.__dict__ for f in report.warnings],
                    "findings": [f.__dict__ for f in report.findings],
                },
                indent=2,
            )
        )
    else:
        print(format_validation_report(report))
    return 0 if report.ok else 1


def cmd_doctor(args: argparse.Namespace) -> int:
    root = _root(args.root)
    if args.fix:
        preliminary = diagnose_repo(root)
        apply_safe_fixes(root, preliminary)
        report = diagnose_repo(root)
        report.fixes_applied = preliminary.fixes_applied
    else:
        report = diagnose_repo(root)
    print(format_doctor_report(report))
    return 0 if report.ok else 1


def cmd_graph_build(args: argparse.Namespace) -> int:
    root = _root(args.root)
    graph = build_skill_graph(root)
    print(f"Built skill graph: {graph['node_count']} nodes, {graph['edge_count']} edges")
    print(f"Output: {root / '.skilgraph' / 'graph.json'}")
    return 0


def cmd_graph_export_html(args: argparse.Namespace) -> int:
    root = _root(args.root)
    rebuild_if_stale(root)
    output = Path(args.output).resolve() if args.output else None
    out = export_graph_html(root, output=output)
    print(f"Exported interactive graph: {out}")
    return 0


def cmd_query(args: argparse.Namespace) -> int:
    root = _root(args.root)
    rebuild_if_stale(root)
    result = query_graph(root, args.question, budget=args.budget)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(format_query_result(result))
    return 0


def cmd_path(args: argparse.Namespace) -> int:
    root = _root(args.root)
    rebuild_if_stale(root)
    result = shortest_path(root, args.source, args.target)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print(format_path_result(result))
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    root = _root(args.root)
    rebuild_if_stale(root)
    result = explain_node(root, args.node)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print(format_explain_result(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="skilgraph", description="SkilGraph skill lifecycle CLI")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Initialize a SkilGraph repo")
    init_p.add_argument("path", nargs="?", default=".", help="Target directory")
    init_p.set_defaults(func=cmd_init)

    list_p = sub.add_parser("list", help="List registered skills")
    list_p.add_argument("--root", help="SkilGraph repo root")
    list_p.add_argument("--json", action="store_true")
    list_p.add_argument(
        "-v", "--verbose", action="store_true", help="Show line counts and reference stats"
    )
    list_p.set_defaults(func=cmd_list)

    create_p = sub.add_parser("create", help="Scaffold a new skill")
    create_p.add_argument("name", help="Skill name (kebab-case)")
    create_p.add_argument("--description", required=True, help="Skill description for discovery")
    create_p.add_argument("--root", help="SkilGraph repo root")
    create_p.add_argument("--tag", dest="tags", action="append", default=[])
    create_p.set_defaults(func=cmd_create)

    log_p = sub.add_parser("log", help="Log an improvement issue after skill use")
    log_p.add_argument("skill", help="Skill name")
    log_p.add_argument("--type", required=True, choices=sorted(ISSUE_TYPES))
    log_p.add_argument("--summary", required=True)
    log_p.add_argument("--detail")
    log_p.add_argument("--wrapper", choices=sorted(WRAPPERS))
    log_p.add_argument("--request")
    log_p.add_argument("--step")
    log_p.add_argument("--expected")
    log_p.add_argument("--actual")
    log_p.add_argument("--root")
    log_p.set_defaults(func=cmd_log)

    use_p = sub.add_parser("use", help="Record skill use and optional project impact trace")
    use_p.add_argument("skill")
    use_p.add_argument("--target", help="Project file or area affected (e.g. pages/dashboard.html)")
    use_p.add_argument("--reference", help="Skill reference loaded (e.g. references/foo.md)")
    use_p.add_argument("--outcome", choices=sorted(OUTCOMES), help="Impact on the target")
    use_p.add_argument("--summary", help="What changed or was added")
    use_p.add_argument("--method", choices=sorted(METHODS), help="How context was discovered")
    use_p.add_argument("--budget", type=int, dest="budget", help="Query token budget used")
    use_p.add_argument("--files-loaded", type=int, help="Number of source files loaded")
    use_p.add_argument(
        "--tokens-saved", type=int, help="Estimated tokens saved vs loading all skills"
    )
    use_p.add_argument("--wrapper", choices=sorted(WRAPPERS))
    use_p.add_argument("--root")
    use_p.set_defaults(func=cmd_use)

    impact_p = sub.add_parser(
        "impact", help="Show skill-to-target impact traces and context savings"
    )
    impact_p.add_argument("--skill", help="Filter by skill name")
    impact_p.add_argument("--target", help="Filter by project target path")
    impact_p.add_argument("--outcome", choices=sorted(OUTCOMES))
    impact_p.add_argument("--json", action="store_true")
    impact_p.add_argument("--root")
    impact_p.set_defaults(func=cmd_impact)

    issues_p = sub.add_parser("issues", help="List issues for a skill")
    issues_p.add_argument("skill")
    issues_p.add_argument("--status", choices=["open", "triaged", "resolved", "wontfix"])
    issues_p.add_argument("--json", action="store_true")
    issues_p.add_argument("--root")
    issues_p.set_defaults(func=cmd_issues)

    resolve_p = sub.add_parser("resolve", help="Resolve an issue")
    resolve_p.add_argument("skill")
    resolve_p.add_argument("issue_id")
    resolve_p.add_argument(
        "--action",
        required=True,
        choices=["skill_revision", "reference_add", "reference_update", "no_change"],
    )
    resolve_p.add_argument("--notes")
    resolve_p.add_argument("--target-version")
    resolve_p.add_argument("--root")
    resolve_p.set_defaults(func=cmd_resolve)

    review_p = sub.add_parser("review", help="Review open issues for a skill")
    review_p.add_argument("skill")
    review_p.add_argument("--root")
    review_p.set_defaults(func=cmd_review)

    improve_p = sub.add_parser("improve", help="Generate (and optionally apply) improvement plan")
    improve_p.add_argument("skill")
    improve_p.add_argument(
        "--apply", action="store_true", help="Bump version, resolve issues, record changelog"
    )
    improve_p.add_argument("--root")
    improve_p.set_defaults(func=cmd_improve)

    sync_p = sub.add_parser("sync", help="Sync skills to wrapper adapter paths")
    sync_p.add_argument("--target", default="all", choices=["all", *sorted(ADAPTERS.keys())])
    sync_p.add_argument("--scope", default="project", choices=["project", "global"])
    sync_p.add_argument("--root")
    sync_p.set_defaults(func=cmd_sync)

    validate_p = sub.add_parser("validate", help="Validate skills, manifests, and registry")
    validate_p.add_argument("--root")
    validate_p.add_argument("--json", action="store_true")
    validate_p.set_defaults(func=cmd_validate)

    doctor_p = sub.add_parser("doctor", help="Full repo health check and troubleshooter")
    doctor_p.add_argument("--root")
    doctor_p.add_argument(
        "--fix",
        action="store_true",
        help="Apply safe auto-repairs (registry sync, graph rebuild, adapter sync)",
    )
    doctor_p.set_defaults(func=cmd_doctor)

    graph_p = sub.add_parser("graph", help="Skill knowledge graph (build, query, path, explain)")
    graph_sub = graph_p.add_subparsers(dest="graph_command", required=True)
    graph_build_p = graph_sub.add_parser("build", help="Build or rebuild the skill graph")
    graph_build_p.add_argument("--root")
    graph_build_p.set_defaults(func=cmd_graph_build)

    graph_export_p = graph_sub.add_parser("export", help="Export the skill graph")
    graph_export_sub = graph_export_p.add_subparsers(dest="export_format", required=True)
    graph_export_html_p = graph_export_sub.add_parser(
        "html", help="Export an interactive HTML visualization"
    )
    graph_export_html_p.add_argument(
        "--output", help="Output path (default: graph.html_output in config)"
    )
    graph_export_html_p.add_argument("--root")
    graph_export_html_p.set_defaults(func=cmd_graph_export_html)

    query_p = sub.add_parser("query", help="Query skill graph before loading full skills")
    query_p.add_argument("question", help="Natural language question")
    query_p.add_argument("--budget", type=int, default=1500, help="Token budget cap")
    query_p.add_argument("--json", action="store_true")
    query_p.add_argument("--root")
    query_p.set_defaults(func=cmd_query)

    path_p = sub.add_parser("path", help="Shortest path between two skill graph nodes")
    path_p.add_argument("source", help="Source skill or node label")
    path_p.add_argument("target", help="Target skill or node label")
    path_p.add_argument("--json", action="store_true")
    path_p.add_argument("--root")
    path_p.set_defaults(func=cmd_path)

    explain_p = sub.add_parser("explain", help="Explain a skill graph node and its neighbors")
    explain_p.add_argument("node", help="Skill name or node label")
    explain_p.add_argument("--json", action="store_true")
    explain_p.add_argument("--root")
    explain_p.set_defaults(func=cmd_explain)

    return parser


def _configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        with contextlib.suppress(AttributeError, ValueError, OSError):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    _configure_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except (ValueError, FileExistsError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
