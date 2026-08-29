from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from json import JSONDecodeError
from pathlib import Path
from typing import Any, Literal

import yaml

from skilgraph.adapters import ADAPTERS, adapter_project_root, expand_path
from skilgraph.graph.build import graph_is_stale
from skilgraph.graph.export_html import default_html_path
from skilgraph.graph.store import graph_exists, graph_path, load_graph
from skilgraph.registry import list_skills, sync_registry_from_disk
from skilgraph.trace import list_traces, summarize_impact
from skilgraph.validation import (
    ValidationReport,
    format_validation_report,
    skill_stats,
    validate_repo,
)

Severity = Literal["error", "warning", "info"]
REF_LINK_PATTERN = re.compile(r"\[([^\]]+)\]\((references/[^)]+)\)")

FIX_HINTS: dict[str, str] = {
    "CONFIG_MISSING": "Run `skilgraph init` to create `.skilgraph/config.yaml`.",
    "CONFIG_YAML": "Fix YAML syntax in `.skilgraph/config.yaml`, then re-run `skilgraph doctor`.",
    "REGISTRY_MISSING": "Run `skilgraph init` or create `registry/index.json`.",
    "REGISTRY_JSON": "Repair JSON in `registry/index.json` (or restore from git), then run `skilgraph doctor`.",
    "REGISTRY_ENTRY": "Fix registry/index.json so `skills` is a list of objects with string `name` fields.",
    "SKILLS_DIR_MISSING": "Run `skilgraph init` to create the `skills/` directory.",
    "REGISTRY_ORPHAN": "Run `skilgraph list` or `skilgraph doctor --fix` to refresh the registry from disk.",
    "REGISTRY_STALE": "Remove the stale registry entry or restore the missing skill directory.",
    "SKILL_MD_MISSING": "Add `SKILL.md` to the skill folder or remove the empty directory.",
    "MANIFEST_MISSING": "Re-create the skill with `skilgraph create <name>` or restore `.skilgraph/manifest.json`.",
    "MANIFEST_JSON": "Fix JSON in the skill manifest or re-scaffold the skill.",
    "NAME_MISMATCH": "Set frontmatter `name` to match the skill directory name.",
    "FRONTMATTER_NAME": "Add a `name` field to SKILL.md frontmatter.",
    "FRONTMATTER_DESC": "Add a `description` field to SKILL.md frontmatter.",
    "BROKEN_REFERENCE": "Create the missing reference file or remove the broken link from SKILL.md.",
    "GRAPH_MISSING": "Run `skilgraph graph build`.",
    "GRAPH_JSON": "Delete the corrupt graph file and run `skilgraph graph build`.",
    "GRAPH_STALE": "Run `skilgraph graph build` or `skilgraph doctor --fix`.",
    "ADAPTER_DIR_MISSING": "Run `skilgraph sync --target {adapter}`.",
    "ADAPTER_SKILL_MISSING": "Run `skilgraph sync --target {adapter}` or `skilgraph sync --target all`.",
    "ADAPTER_SKILL_BROKEN": "Run `skilgraph sync --target {adapter}` to repair adapter links.",
    "ADAPTER_OUT_OF_SYNC": "Run `skilgraph sync --target all` to refresh wrapper paths.",
}


@dataclass
class DoctorFinding:
    severity: Severity
    code: str
    message: str
    fix: str | None = None
    skill: str | None = None

    def format(self) -> str:
        skill = f" [{self.skill}]" if self.skill else ""
        line = f"{self.severity.upper()}{skill} {self.code}: {self.message}"
        if self.fix:
            line += f"\n  Fix: {self.fix}"
        return line


@dataclass
class DoctorReport:
    root: Path
    findings: list[DoctorFinding] = field(default_factory=list)
    validation: ValidationReport | None = None
    skills: list[dict[str, Any]] = field(default_factory=list)
    graph_summary: dict[str, Any] | None = None
    adapter_summary: dict[str, dict[str, Any]] = field(default_factory=dict)
    fixes_applied: list[str] = field(default_factory=list)

    @property
    def errors(self) -> list[DoctorFinding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[DoctorFinding]:
        return [f for f in self.findings if f.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def add(
        self,
        severity: Severity,
        code: str,
        message: str,
        *,
        fix: str | None = None,
        skill: str | None = None,
    ) -> None:
        if fix is None:
            fix = FIX_HINTS.get(code)
        self.findings.append(DoctorFinding(severity, code, message, fix, skill))


def _check_config(root: Path, report: DoctorReport) -> bool:
    config_path = root / ".skilgraph" / "config.yaml"
    if not config_path.exists():
        report.add("error", "CONFIG_MISSING", f"Missing {config_path.relative_to(root)}")
        return False
    try:
        with config_path.open(encoding="utf-8") as handle:
            yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        report.add("error", "CONFIG_YAML", f"Invalid config YAML: {exc}")
        return False
    return True


def _check_registry(root: Path, report: DoctorReport) -> bool:
    registry_path = root / "registry" / "index.json"
    if not registry_path.exists():
        report.add("error", "REGISTRY_MISSING", "Missing registry/index.json")
        return False
    try:
        json.loads(registry_path.read_text(encoding="utf-8"))
    except JSONDecodeError as exc:
        report.add("error", "REGISTRY_JSON", f"Invalid registry JSON: {exc}")
        return False
    return True


def _check_skills_dir(root: Path, report: DoctorReport) -> bool:
    if not (root / "skills").is_dir():
        report.add("error", "SKILLS_DIR_MISSING", "Missing skills/ directory")
        return False
    return True


def _check_broken_references(root: Path, report: DoctorReport) -> None:
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return
    for skill_path in sorted(skills_root.iterdir()):
        if not skill_path.is_dir():
            continue
        skill_md = skill_path / "SKILL.md"
        if not skill_md.exists():
            continue
        body = skill_md.read_text(encoding="utf-8")
        for match in REF_LINK_PATTERN.finditer(body):
            link_label, ref_rel = match.group(1), match.group(2)
            ref_path = skill_path / ref_rel
            if ref_path.exists():
                continue
            report.add(
                "error",
                "BROKEN_REFERENCE",
                f"Missing reference '{ref_rel}' linked as '{link_label}'",
                skill=skill_path.name,
            )


def _check_graph(root: Path, report: DoctorReport) -> None:
    path = graph_path(root)
    if not graph_exists(root):
        report.add("warning", "GRAPH_MISSING", "Skill graph has not been built")
        return
    try:
        graph = load_graph(root)
    except JSONDecodeError as exc:
        report.add("error", "GRAPH_JSON", f"Corrupt graph at {path.relative_to(root)}: {exc}")
        return

    report.graph_summary = {
        "nodes": graph.get("node_count", len(graph.get("nodes", []))),
        "edges": graph.get("edge_count", len(graph.get("edges", []))),
        "built_at": graph.get("built_at", graph.get("updated_at", "?")),
        "html_path": default_html_path(root),
    }
    if graph_is_stale(root):
        report.add("warning", "GRAPH_STALE", "Skill graph is out of date with current skills")


def _expected_adapter_target(root: Path, skill_name: str) -> Path:
    return (root / "skills" / skill_name).resolve()


def _check_adapters(root: Path, skill_names: list[str], report: DoctorReport) -> None:
    expected = set(skill_names)
    workspace = adapter_project_root(root)
    for adapter_name, adapter in ADAPTERS.items():
        base = expand_path(adapter.spec.project_path, workspace)
        summary: dict[str, Any] = {
            "path": str(base.relative_to(workspace))
            if base.is_relative_to(workspace)
            else str(base),
            "expected": len(expected),
            "present": 0,
            "missing": [],
            "broken": [],
        }

        if not base.is_dir():
            summary["missing"] = sorted(expected)
            report.adapter_summary[adapter_name] = summary
            if expected:
                report.add(
                    "warning",
                    "ADAPTER_DIR_MISSING",
                    f"{adapter_name} adapter path missing ({summary['path']})",
                    fix=FIX_HINTS["ADAPTER_DIR_MISSING"].format(adapter=adapter_name),
                )
            continue

        present_names: set[str] = set()
        for entry in base.iterdir():
            if not entry.is_dir() and not entry.is_symlink():
                continue
            present_names.add(entry.name)

        for skill_name in sorted(expected):
            target = base / skill_name
            canonical = _expected_adapter_target(root, skill_name)
            if not target.exists():
                summary["missing"].append(skill_name)
                continue

            ok = False
            if adapter.spec.symlink:
                if target.is_symlink():
                    try:
                        ok = target.resolve() == canonical
                    except OSError:
                        ok = False
                if not ok:
                    summary["broken"].append(skill_name)
                    continue
            elif (target / "SKILL.md").is_file():
                ok = True
            else:
                summary["broken"].append(skill_name)
                continue

            if ok:
                summary["present"] += 1

        report.adapter_summary[adapter_name] = summary
        if summary["missing"]:
            report.add(
                "warning",
                "ADAPTER_SKILL_MISSING",
                f"{adapter_name}: {len(summary['missing'])} skill(s) not synced ({', '.join(summary['missing'])})",
                fix=FIX_HINTS["ADAPTER_SKILL_MISSING"].format(adapter=adapter_name),
            )
        if summary["broken"]:
            report.add(
                "warning",
                "ADAPTER_SKILL_BROKEN",
                f"{adapter_name}: {len(summary['broken'])} broken adapter link(s) ({', '.join(summary['broken'])})",
                fix=FIX_HINTS["ADAPTER_SKILL_BROKEN"].format(adapter=adapter_name),
            )


def diagnose_repo(root: Path) -> DoctorReport:
    report = DoctorReport(root=root)

    config_ok = _check_config(root, report)
    registry_ok = _check_registry(root, report)
    skills_ok = _check_skills_dir(root, report)

    if not (config_ok and registry_ok and skills_ok):
        return report

    report.validation = validate_repo(root)
    for finding in report.validation.findings:
        if finding.severity == "info":
            continue
        report.add(
            finding.severity,
            finding.code,
            finding.message,
            skill=finding.skill,
        )

    report.skills = list_skills(root)
    skill_names = sorted(
        p.name for p in (root / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").exists()
    )

    _check_broken_references(root, report)
    _check_graph(root, report)
    _check_adapters(root, skill_names, report)

    if skill_names and any(
        summary.get("missing") or summary.get("broken")
        for summary in report.adapter_summary.values()
    ):
        report.add(
            "info",
            "ADAPTER_OUT_OF_SYNC",
            "One or more adapter targets need syncing",
            fix=FIX_HINTS["ADAPTER_OUT_OF_SYNC"],
        )

    return report


def apply_safe_fixes(root: Path, report: DoctorReport) -> None:
    """Apply non-destructive repairs: registry sync, graph rebuild, adapter sync."""
    from skilgraph.adapters import sync_all
    from skilgraph.graph.build import build_skill_graph

    if _check_registry(root, DoctorReport(root=root)):
        sync_registry_from_disk(root)
        report.fixes_applied.append("Synced registry from disk")

    if not graph_exists(root) or graph_is_stale(root):
        build_skill_graph(root)
        report.fixes_applied.append("Rebuilt skill graph")

    skill_names = [
        p.name for p in (root / "skills").iterdir() if p.is_dir() and (p / "SKILL.md").exists()
    ]
    if skill_names:
        sync_all(root)
        report.fixes_applied.append("Synced all adapter targets")


def format_doctor_report(report: DoctorReport) -> str:
    lines = [
        "# SkilGraph doctor",
        "",
        f"Repo: {report.root}",
        f"Skills: {len(report.skills)}",
    ]

    error_count = len(report.errors)
    warning_count = len(report.warnings)
    status = "PASS" if report.ok else "FAIL"
    lines.append(f"Validation: {status} ({error_count} errors, {warning_count} warnings)")
    lines.append("")

    if report.fixes_applied:
        lines.append("## Fixes applied")
        for item in report.fixes_applied:
            lines.append(f"- {item}")
        lines.append("")

    if report.skills:
        lines.append("## Skill health")
        for entry in report.skills:
            stats = skill_stats(report.root, entry["name"])
            invocations = stats.get("metrics", {}).get("invocations", 0)
            lines.append(
                f"- {entry['name']} v{entry['version']}: "
                f"{stats['skill_md_lines']} lines, {stats['reference_count']} refs, "
                f"{stats['open_issues']} open issues, {invocations} invocations"
            )
        lines.append("")

    traces = list_traces(report.root)
    if traces:
        impact = summarize_impact(traces)
        lines.append("## Skill impact")
        lines.append(f"- Traces: {impact['total']}")
        outcome_parts = [f"{k} {v}" for k, v in impact["by_outcome"].items() if v]
        if outcome_parts:
            lines.append(f"- Outcomes: {', '.join(outcome_parts)}")
        if impact["tokens_saved_estimate"]:
            lines.append(f"- Context saved (est.): ~{impact['tokens_saved_estimate']:,} tokens")
        if impact["by_target"]:
            top = list(impact["by_target"].items())[:5]
            lines.append("- Top targets: " + ", ".join(f"{t} ({n})" for t, n in top))
        lines.append("- Details: `skilgraph impact`")
        lines.append("")

    if report.graph_summary:
        gs = report.graph_summary
        lines.append("## Skill graph")
        lines.append(f"- Nodes: {gs['nodes']}")
        lines.append(f"- Edges: {gs['edges']}")
        lines.append(f"- Built: {gs['built_at']}")
        lines.append('- Query: `skilgraph query "<question>" --budget 1500`')
        html_path = gs["html_path"]
        if html_path.is_file():
            rel = (
                html_path.relative_to(report.root)
                if html_path.is_relative_to(report.root)
                else html_path
            )
            lines.append(f"- HTML export: {rel}")
        else:
            lines.append("- HTML export: not generated. Run `skilgraph graph export html`.")
        lines.append("")
    elif graph_exists(report.root) is False:
        lines.append("## Skill graph")
        lines.append("- Not built. Run `skilgraph graph build`.")
        lines.append("")

    if report.adapter_summary:
        lines.append("## Adapter targets")
        for name, summary in report.adapter_summary.items():
            missing = len(summary.get("missing", []))
            broken = len(summary.get("broken", []))
            status_note = "ok"
            if missing or broken:
                status_note = f"{summary.get('present', 0)}/{summary.get('expected', 0)} synced"
                if missing:
                    status_note += f", {missing} missing"
                if broken:
                    status_note += f", {broken} broken"
            lines.append(f"- {name}: {summary['path']} ({status_note})")
        lines.append("")

    actionable = [f for f in report.findings if f.severity in {"error", "warning"}]
    if actionable:
        lines.append("## Issues and fixes")
        for finding in actionable:
            lines.append(f"- {finding.format()}")
        lines.append("")

    if report.validation and not actionable:
        lines.append(format_validation_report(report.validation))
        lines.append("")

    if report.ok and not report.warnings:
        lines.append("All checks passed. Run `skilgraph sync --target all` to refresh adapters.")
    elif report.ok:
        lines.append(
            "No blocking errors. Address warnings above, or run `skilgraph doctor --fix` for safe auto-repairs."
        )
    else:
        lines.append("Fix errors above, then re-run `skilgraph doctor`.")

    return "\n".join(lines).rstrip()
