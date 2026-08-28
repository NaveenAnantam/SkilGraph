from __future__ import annotations

from pathlib import Path

from skilgraph.cli import main
from skilgraph.create import create_skill
from skilgraph.doctor import apply_safe_fixes, diagnose_repo
from skilgraph.graph.build import build_skill_graph


def test_doctor_reports_missing_graph(temp_repo: Path):
    create_skill(temp_repo, "doc-skill", "Doctor test skill for missing graph detection.")
    graph_file = temp_repo / ".skilgraph" / "graph.json"
    if graph_file.exists():
        graph_file.unlink()
    report = diagnose_repo(temp_repo)
    codes = {finding.code for finding in report.findings}
    assert "GRAPH_MISSING" in codes


def test_doctor_reports_broken_reference(temp_repo: Path):
    create_skill(temp_repo, "broken-ref", "Broken reference doctor test skill.")
    skill_md = temp_repo / "skills" / "broken-ref" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8") + "\nSee [missing](references/does-not-exist.md).\n",
        encoding="utf-8",
    )
    report = diagnose_repo(temp_repo)
    assert any(f.code == "BROKEN_REFERENCE" for f in report.errors)


def test_doctor_reports_invalid_registry(temp_repo: Path):
    create_skill(temp_repo, "reg-skill", "Registry error doctor test skill.")
    (temp_repo / "registry" / "index.json").write_text("{not json", encoding="utf-8")
    report = diagnose_repo(temp_repo)
    assert any(f.code == "REGISTRY_JSON" for f in report.errors)


def test_doctor_fix_rebuilds_graph_and_syncs_adapters(temp_repo: Path):
    create_skill(temp_repo, "fix-skill", "Doctor auto-fix integration test skill.")
    report = diagnose_repo(temp_repo)
    apply_safe_fixes(temp_repo, report)
    follow_up = diagnose_repo(temp_repo)
    assert not any(f.code == "GRAPH_MISSING" for f in follow_up.findings)
    assert (temp_repo / ".cursor" / "skills" / "fix-skill" / "SKILL.md").exists()


def test_cli_doctor_fix(temp_repo: Path):
    create_skill(temp_repo, "cli-fix", "CLI doctor fix flag test skill.")
    code = main(["doctor", "--fix", "--root", str(temp_repo)])
    assert code == 0
    assert (temp_repo / ".skilgraph" / "graph.json").exists()


def test_doctor_reports_stale_graph(temp_repo: Path):
    create_skill(temp_repo, "stale-skill", "Stale graph doctor test skill.")
    build_skill_graph(temp_repo)
    skill_md = temp_repo / "skills" / "stale-skill" / "SKILL.md"
    skill_md.write_text(skill_md.read_text(encoding="utf-8") + "\n## Updated\n", encoding="utf-8")
    report = diagnose_repo(temp_repo)
    assert any(f.code == "GRAPH_STALE" for f in report.warnings)


def test_validate_handles_invalid_registry(temp_repo: Path):
    from skilgraph.validation import validate_repo

    (temp_repo / "registry" / "index.json").write_text("{bad", encoding="utf-8")
    report = validate_repo(temp_repo)
    assert any(f.code == "REGISTRY_JSON" for f in report.errors)


def test_validate_rejects_malformed_registry_entries(temp_repo: Path):
    from skilgraph.validation import validate_repo

    (temp_repo / "registry" / "index.json").write_text(
        '{"version": 1, "skills": [{"description": "no name"}]}',
        encoding="utf-8",
    )
    report = validate_repo(temp_repo)
    assert any(f.code == "REGISTRY_ENTRY" for f in report.errors)


def test_validate_rejects_array_registry_root(temp_repo: Path):
    from skilgraph.validation import validate_repo

    (temp_repo / "registry" / "index.json").write_text("[]", encoding="utf-8")
    report = validate_repo(temp_repo)
    assert any(f.code == "REGISTRY_ENTRY" for f in report.errors)


def test_skill_stats_skips_non_object_issue_files(temp_repo: Path):
    from skilgraph.validation import skill_stats

    create_skill(temp_repo, "issue-shape", "Issue shape validation test skill.")
    issues_dir = temp_repo / "skills" / "issue-shape" / ".skilgraph" / "issues"
    (issues_dir / "ISS-0001.json").write_text("[]", encoding="utf-8")
    stats = skill_stats(temp_repo, "issue-shape")
    assert stats["open_issues"] == 0
