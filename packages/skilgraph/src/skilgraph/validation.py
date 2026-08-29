from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from skilgraph.paths import load_config, load_manifest, parse_frontmatter, skill_dir
from skilgraph.schema_validate import validate_instance

Severity = Literal["error", "warning", "info"]
NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")


@dataclass
class Finding:
    severity: Severity
    skill: str | None
    code: str
    message: str

    def format(self) -> str:
        prefix = self.severity.upper()
        skill = f" [{self.skill}]" if self.skill else ""
        return f"{prefix}{skill} {self.code}: {self.message}"


@dataclass
class ValidationReport:
    findings: list[Finding] = field(default_factory=list)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def add(self, severity: Severity, code: str, message: str, skill: str | None = None) -> None:
        self.findings.append(Finding(severity, skill, code, message))


def _skill_names_on_disk(root: Path) -> list[str]:
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return []
    return sorted(p.name for p in skills_root.iterdir() if p.is_dir() and (p / "SKILL.md").exists())


def validate_skill(root: Path, name: str, *, max_lines: int = 500) -> ValidationReport:
    report = ValidationReport()
    base = skill_dir(root, name)
    skill_md = base / "SKILL.md"
    manifest_path = base / ".skilgraph" / "manifest.json"

    if not NAME_PATTERN.match(name):
        report.add("error", "NAME_FORMAT", f"Invalid skill name '{name}'", name)

    if not skill_md.exists():
        report.add("error", "SKILL_MD_MISSING", "SKILL.md is required", name)
        return report

    frontmatter = parse_frontmatter(skill_md)
    fm_name = frontmatter.get("name", "")
    fm_desc = frontmatter.get("description", "")

    if not fm_name:
        report.add("error", "FRONTMATTER_NAME", "Missing frontmatter 'name'", name)
    elif fm_name != name:
        report.add(
            "error", "NAME_MISMATCH", f"Frontmatter name '{fm_name}' != directory '{name}'", name
        )
    elif not NAME_PATTERN.match(fm_name):
        report.add(
            "error", "FRONTMATTER_NAME_FORMAT", f"Frontmatter name '{fm_name}' invalid", name
        )

    if not fm_desc:
        report.add("error", "FRONTMATTER_DESC", "Missing frontmatter 'description'", name)
    elif len(fm_desc) > 1024:
        report.add(
            "error", "DESC_TOO_LONG", f"Description is {len(fm_desc)} chars (max 1024)", name
        )
    elif len(fm_desc) < 20:
        report.add("warning", "DESC_SHORT", "Description may be too vague for discovery", name)

    line_count = len(skill_md.read_text(encoding="utf-8").splitlines())
    if line_count > max_lines:
        report.add(
            "warning",
            "SKILL_MD_LONG",
            f"SKILL.md has {line_count} lines (target <= {max_lines}); move detail to references/",
            name,
        )
    else:
        report.add("info", "SKILL_MD_LINES", f"SKILL.md: {line_count} lines", name)

    refs_dir = base / "references"
    ref_count = len(list(refs_dir.glob("*.md"))) if refs_dir.is_dir() else 0
    report.add("info", "REFERENCE_COUNT", f"references/: {ref_count} file(s)", name)

    if not manifest_path.exists():
        report.add("error", "MANIFEST_MISSING", "Missing .skilgraph/manifest.json", name)
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            report.add("error", "MANIFEST_JSON", f"Invalid manifest JSON: {exc}", name)
            manifest = {}

        version = manifest.get("version", "")
        if not VERSION_PATTERN.match(version):
            report.add("error", "VERSION_FORMAT", f"Invalid version '{version}'", name)

        if manifest.get("name") and manifest["name"] != name:
            report.add("warning", "MANIFEST_NAME", "Manifest name differs from directory", name)

        for message in validate_instance(manifest, "skill-manifest.schema.json"):
            report.add("error", "MANIFEST_SCHEMA", message, name)

    issues_dir = base / ".skilgraph" / "issues"
    if issues_dir.is_dir():
        for issue_file in issues_dir.glob("ISS-*.json"):
            try:
                issue = json.loads(issue_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                report.add("error", "ISSUE_JSON", f"{issue_file.name}: {exc}", name)
                continue
            issue_id = issue.get("id")
            if not isinstance(issue_id, str) or not issue_id.startswith("ISS-"):
                report.add("error", "ISSUE_ID", f"{issue_file.name}: invalid id", name)
            for message in validate_instance(issue, "issue.schema.json"):
                report.add("error", "ISSUE_SCHEMA", f"{issue_file.name}: {message}", name)

    return report


def validate_repo(root: Path) -> ValidationReport:
    report = ValidationReport()
    config = load_config(root)

    if not (root / "registry" / "index.json").exists():
        report.add("error", "REGISTRY_MISSING", "Missing registry/index.json")
        return report

    if not (root / "skills").is_dir():
        report.add("error", "SKILLS_DIR_MISSING", "Missing skills/ directory")
        return report

    try:
        registry = json.loads((root / "registry" / "index.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("error", "REGISTRY_JSON", f"Invalid registry JSON: {exc}")
        return report

    if not isinstance(registry, dict):
        report.add("error", "REGISTRY_ENTRY", "registry/index.json root must be an object")
        return report

    for message in validate_instance(registry, "registry.schema.json"):
        report.add("error", "REGISTRY_SCHEMA", message)

    skills = registry.get("skills", [])
    if not isinstance(skills, list):
        report.add("error", "REGISTRY_ENTRY", "registry.skills must be a list")
        return report

    registry_names: set[str] = set()
    for index, entry in enumerate(skills):
        if not isinstance(entry, dict):
            report.add("error", "REGISTRY_ENTRY", f"registry.skills[{index}] must be an object")
            continue
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            report.add("error", "REGISTRY_ENTRY", f"registry.skills[{index}] missing string 'name'")
            continue
        registry_names.add(name)
    disk_names = set(_skill_names_on_disk(root))

    for name in sorted(disk_names - registry_names):
        report.add("warning", "REGISTRY_ORPHAN", f"Skill on disk but not in registry: {name}", name)
    for name in sorted(registry_names - disk_names):
        report.add("warning", "REGISTRY_STALE", f"In registry but missing on disk: {name}", name)

    token_budget = config.get("token_budget") or {}
    max_lines = token_budget.get("skill_md_max_lines", 500)
    for name in sorted(disk_names):
        skill_report = validate_skill(root, name, max_lines=max_lines)
        report.findings.extend(skill_report.findings)

    return report


def format_validation_report(report: ValidationReport) -> str:
    lines = [
        "# SkilGraph validation",
        "",
        f"Errors: {len(report.errors)} | Warnings: {len(report.warnings)} | Status: {'PASS' if report.ok else 'FAIL'}",
        "",
    ]

    if not report.findings:
        lines.append("No skills to validate.")
        return "\n".join(lines)

    for severity in ("error", "warning", "info"):
        items = [f for f in report.findings if f.severity == severity]
        if not items:
            continue
        lines.append(f"## {severity.title()}s")
        for item in items:
            lines.append(f"- {item.format()}")
        lines.append("")

    return "\n".join(lines).rstrip()


def skill_stats(root: Path, name: str) -> dict[str, Any]:
    skill_md = skill_dir(root, name) / "SKILL.md"
    refs = skill_dir(root, name) / "references"
    manifest_path = skill_dir(root, name) / ".skilgraph" / "manifest.json"

    stats: dict[str, Any] = {
        "name": name,
        "skill_md_lines": len(skill_md.read_text(encoding="utf-8").splitlines())
        if skill_md.exists()
        else 0,
        "reference_count": len(list(refs.glob("*.md"))) if refs.is_dir() else 0,
    }

    if manifest_path.exists():
        manifest = load_manifest(root, name)
        stats["version"] = manifest.get("version", "?")
        stats["metrics"] = manifest.get("metrics", {})

    issues_dir = skill_dir(root, name) / ".skilgraph" / "issues"
    open_issues = 0
    if issues_dir.is_dir():
        for path in issues_dir.glob("ISS-*.json"):
            try:
                issue = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if not isinstance(issue, dict):
                continue
            if issue.get("status") == "open":
                open_issues += 1
    stats["open_issues"] = open_issues
    return stats
