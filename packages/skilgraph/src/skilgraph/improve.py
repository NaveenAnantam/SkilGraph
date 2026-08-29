from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from skilgraph.issues import list_issues
from skilgraph.paths import bump_patch, load_config, load_manifest, save_manifest, utc_now
from skilgraph.registry import sync_registry_from_disk, upsert_skill


def review_skill(root: Path, skill: str) -> dict[str, Any]:
    """Summarize open issues and recommend whether to revise."""
    config = load_config(root)
    threshold = config.get("improvement", {}).get("review_threshold", 3)
    actionable = set(
        config.get("improvement", {}).get("actionable_types", ["gap", "correction", "friction"])
    )

    manifest = load_manifest(root, skill)
    open_issues = list_issues(root, skill, status="open")
    actionable_issues = [issue for issue in open_issues if issue["type"] in actionable]

    by_type = Counter(issue["type"] for issue in open_issues)
    by_wrapper: Counter[str] = Counter()
    for issue in open_issues:
        wrapper = issue.get("context", {}).get("wrapper", "unknown")
        by_wrapper[wrapper] += 1

    recommend_revision = len(actionable_issues) >= threshold

    return {
        "skill": skill,
        "version": manifest["version"],
        "open_issues": len(open_issues),
        "actionable_issues": len(actionable_issues),
        "review_threshold": threshold,
        "recommend_revision": recommend_revision,
        "by_type": dict(by_type),
        "by_wrapper": dict(by_wrapper),
        "issues": open_issues,
    }


def format_review(report: dict[str, Any]) -> str:
    lines = [
        f"# Skill review: {report['skill']} (v{report['version']})",
        "",
        f"- Open issues: {report['open_issues']} ({report['actionable_issues']} actionable)",
        f"- Review threshold: {report['review_threshold']}",
        f"- Recommend revision: {'yes' if report['recommend_revision'] else 'no'}",
        "",
    ]

    if report["by_type"]:
        lines.append("## By type")
        for key, count in sorted(report["by_type"].items()):
            lines.append(f"- {key}: {count}")
        lines.append("")

    if report["by_wrapper"]:
        lines.append("## By wrapper")
        for key, count in sorted(report["by_wrapper"].items()):
            lines.append(f"- {key}: {count}")
        lines.append("")

    if report["issues"]:
        lines.append("## Open issues")
        for issue in report["issues"]:
            wrapper = issue.get("context", {}).get("wrapper", "?")
            lines.append(f"- [{issue['id']}] ({issue['type']}, {wrapper}) {issue['summary']}")
        lines.append("")

    if report["recommend_revision"]:
        lines.extend(
            [
                "## Suggested next step",
                "",
                f"Run `skilgraph improve {report['skill']}` to draft a revision plan from these issues.",
                "",
            ]
        )

    return "\n".join(lines)


def improve_skill(root: Path, skill: str, *, apply: bool = False) -> dict[str, Any]:
    """Turn accumulated issues into a revision plan (and optionally bump version)."""
    report = review_skill(root, skill)
    manifest = load_manifest(root, skill)

    plan_items: list[dict[str, str]] = []
    for issue in report["issues"]:
        if issue["type"] not in {"gap", "correction", "friction", "suggestion"}:
            continue

        action = "update_skill_md"
        if issue["type"] == "gap":
            action = "add_reference_or_step"
        elif issue["type"] == "correction":
            action = "fix_instruction"
        elif issue["type"] == "friction":
            action = "simplify_workflow"

        plan_items.append(
            {
                "issue_id": issue["id"],
                "type": issue["type"],
                "action": action,
                "summary": issue["summary"],
                "detail": issue.get("detail", ""),
            }
        )

    next_version = bump_patch(manifest["version"]) if plan_items else manifest["version"]
    plan = {
        "skill": skill,
        "from_version": manifest["version"],
        "to_version": next_version,
        "generated_at": utc_now(),
        "items": plan_items,
        "instructions": [
            "Edit SKILL.md or add/update references/ based on each plan item.",
            "Keep SKILL.md under 500 lines; move detail to references/.",
            "Resolve issues with `skilgraph resolve` after applying fixes.",
            f"Run `skilgraph improve {skill} --apply` to record the version bump.",
        ],
    }

    if not plan_items:
        plan["instructions"] = ["No actionable issues. Skill is stable."]
        return plan

    if apply:
        from skilgraph.issues import resolve_issue

        manifest["version"] = next_version
        manifest.setdefault("changelog", []).append(
            {
                "version": next_version,
                "date": utc_now(),
                "summary": f"Revision from {len(plan_items)} improvement issue(s)",
                "issue_ids": [item["issue_id"] for item in plan_items],
            }
        )
        manifest.setdefault("metrics", {})
        manifest["metrics"]["revisions"] = manifest["metrics"].get("revisions", 0) + 1
        save_manifest(root, skill, manifest)

        for item in plan_items:
            resolve_issue(
                root,
                skill,
                item["issue_id"],
                action="skill_revision",
                notes=f"Auto-resolved via improve --apply ({item['action']})",
                target_version=next_version,
            )

        upsert_skill(
            root,
            {
                "name": skill,
                "version": next_version,
                "last_improved_at": utc_now(),
            },
        )
        sync_registry_from_disk(root)
        from skilgraph.graph import rebuild_if_stale

        rebuild_if_stale(root)

    return plan


def format_improve_plan(plan: dict[str, Any]) -> str:
    lines = [
        f"# Improvement plan: {plan['skill']}",
        f"v{plan['from_version']} -> v{plan['to_version']}",
        "",
    ]

    if not plan["items"]:
        lines.append("No actionable issues. Skill is stable.")
        return "\n".join(lines)

    lines.append("## Planned changes")
    for item in plan["items"]:
        lines.append(f"- [{item['issue_id']}] **{item['action']}** - {item['summary']}")
        if item["detail"]:
            lines.append(f"  - Detail: {item['detail']}")
    lines.append("")
    lines.append("## Agent instructions")
    for step in plan["instructions"]:
        lines.append(f"- {step}")
    return "\n".join(lines)
