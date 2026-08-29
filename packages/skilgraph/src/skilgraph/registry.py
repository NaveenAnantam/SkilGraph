from __future__ import annotations

import json
from json import JSONDecodeError
from pathlib import Path
from typing import Any

from skilgraph.paths import (
    load_registry,
    parse_frontmatter,
    save_registry,
)


def list_skills(root: Path) -> list[dict[str, Any]]:
    registry = load_registry(root)
    return registry.get("skills", [])


def get_skill(root: Path, name: str) -> dict[str, Any] | None:
    for entry in list_skills(root):
        if entry["name"] == name:
            return entry
    return None


def upsert_skill(root: Path, entry: dict[str, Any]) -> None:
    registry = load_registry(root)
    skills = registry.get("skills", [])
    for index, existing in enumerate(skills):
        if existing["name"] == entry["name"]:
            skills[index] = {**existing, **entry}
            break
    else:
        skills.append(entry)
    registry["skills"] = skills
    save_registry(root, registry)


def sync_registry_from_disk(root: Path) -> None:
    """Refresh registry descriptions/versions from SKILL.md and manifests."""
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return

    registry = load_registry(root)
    by_name = {entry["name"]: entry for entry in registry.get("skills", [])}

    disk_names: set[str] = set()

    for skill_path in sorted(skills_root.iterdir()):
        if not skill_path.is_dir():
            continue
        skill_md = skill_path / "SKILL.md"
        if not skill_md.exists():
            continue

        name = skill_path.name
        disk_names.add(name)
        frontmatter = parse_frontmatter(skill_md)
        manifest_path = skill_path / ".skilgraph" / "manifest.json"
        version = "0.1.0"
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except JSONDecodeError:
                manifest = {}
            version = manifest.get("version", version)

        issues_dir = skill_path / ".skilgraph" / "issues"
        open_issues = 0
        if issues_dir.is_dir():
            for issue_file in issues_dir.glob("ISS-*.json"):
                try:
                    issue = json.loads(issue_file.read_text(encoding="utf-8"))
                except JSONDecodeError:
                    continue
                if issue.get("status") == "open":
                    open_issues += 1

        entry = by_name.get(name, {})
        updated: dict[str, Any] = {
            "name": name,
            "path": f"skills/{name}",
            "version": version,
            "description": frontmatter.get("description", entry.get("description", "")),
            "tags": entry.get("tags", []),
            "status": entry.get("status", "active"),
            "open_issues": open_issues,
        }
        last_improved = entry.get("last_improved_at")
        if last_improved:
            updated["last_improved_at"] = last_improved
        by_name[name] = updated

    registry["skills"] = sorted(
        (by_name[name] for name in sorted(disk_names)),
        key=lambda item: item["name"],
    )
    save_registry(root, registry)
