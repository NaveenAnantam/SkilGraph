from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from skilgraph.graph import rebuild_if_stale
from skilgraph.paths import (
    load_manifest,
    next_issue_id,
    save_manifest,
    skill_issues_dir,
    utc_now,
)
from skilgraph.registry import get_skill, sync_registry_from_disk

ISSUE_TYPES = {"gap", "correction", "friction", "praise", "suggestion"}
WRAPPERS = {"cursor", "claude", "codex", "opencode", "other"}


def log_issue(
    root: Path,
    skill: str,
    issue_type: str,
    summary: str,
    *,
    detail: str | None = None,
    wrapper: str | None = None,
    request: str | None = None,
    step: str | None = None,
    expected: str | None = None,
    actual: str | None = None,
) -> dict[str, Any]:
    if issue_type not in ISSUE_TYPES:
        raise ValueError(
            f"Invalid issue type '{issue_type}'. Choose from: {', '.join(sorted(ISSUE_TYPES))}"
        )

    entry = get_skill(root, skill)
    if entry is None:
        raise ValueError(f"Skill '{skill}' not found in registry")

    manifest = load_manifest(root, skill)
    issues_dir = skill_issues_dir(root, skill)
    issue_id = next_issue_id(issues_dir)

    context: dict[str, str] = {}
    if wrapper:
        if wrapper not in WRAPPERS:
            raise ValueError(f"Invalid wrapper '{wrapper}'")
        context["wrapper"] = wrapper
    if request:
        context["request"] = request
    if step:
        context["step"] = step
    if expected:
        context["expected"] = expected
    if actual:
        context["actual"] = actual

    issue: dict[str, Any] = {
        "id": issue_id,
        "skill": skill,
        "skill_version": manifest["version"],
        "type": issue_type,
        "summary": summary,
        "status": "open",
        "created_at": utc_now(),
    }
    if detail:
        issue["detail"] = detail
    if context:
        issue["context"] = context

    issue_path = issues_dir / f"{issue_id}.json"
    with issue_path.open("w", encoding="utf-8") as handle:
        json.dump(issue, handle, indent=2)
        handle.write("\n")

    manifest.setdefault("metrics", {})
    manifest["metrics"]["issues_logged"] = manifest["metrics"].get("issues_logged", 0) + 1
    save_manifest(root, skill, manifest)
    sync_registry_from_disk(root)
    rebuild_if_stale(root)
    return issue


def list_issues(root: Path, skill: str, *, status: str | None = None) -> list[dict[str, Any]]:
    issues_dir = skill_issues_dir(root, skill)
    if not issues_dir.is_dir():
        return []

    issues: list[dict[str, Any]] = []
    for path in sorted(issues_dir.glob("ISS-*.json")):
        try:
            issue = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(issue, dict):
            continue
        if status and issue.get("status") != status:
            continue
        issues.append(issue)
    return issues


def resolve_issue(
    root: Path,
    skill: str,
    issue_id: str,
    *,
    action: str,
    notes: str | None = None,
    target_version: str | None = None,
) -> dict[str, Any]:
    issue_path = skill_issues_dir(root, skill) / f"{issue_id}.json"
    if not issue_path.exists():
        raise FileNotFoundError(f"Issue '{issue_id}' not found for skill '{skill}'")

    issue = json.loads(issue_path.read_text(encoding="utf-8"))
    issue["status"] = "resolved"
    issue["resolved_at"] = utc_now()
    issue["resolution"] = {
        "action": action,
        "notes": notes or "",
    }
    if target_version:
        issue["resolution"]["target_version"] = target_version

    with issue_path.open("w", encoding="utf-8") as handle:
        json.dump(issue, handle, indent=2)
        handle.write("\n")

    sync_registry_from_disk(root)
    return issue
