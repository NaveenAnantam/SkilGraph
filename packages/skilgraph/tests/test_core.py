from __future__ import annotations

from pathlib import Path

from skilgraph.create import create_skill, init_repo, slugify
from skilgraph.paths import find_repo_root
from skilgraph.improve import improve_skill, review_skill
from skilgraph.issues import list_issues, log_issue, resolve_issue
from skilgraph.metrics import record_invocation
from skilgraph.paths import bump_patch, parse_frontmatter
from skilgraph.registry import list_skills, sync_registry_from_disk
from skilgraph.validation import validate_repo, validate_skill


def test_find_repo_root_monorepo_layout(repo_root: Path):
    resolved = find_repo_root(repo_root)
    assert resolved == repo_root / "instance"


def test_init_repo_copies_schemas(tmp_path: Path):
    init_repo(tmp_path)
    schema_dir = tmp_path / "schema"
    assert schema_dir.is_dir()
    for name in (
        "registry.schema.json",
        "skill-manifest.schema.json",
        "issue.schema.json",
        "trace.schema.json",
    ):
        assert (schema_dir / name).exists()


def test_slugify():
    assert slugify("Deploy Staging") == "deploy-staging"
    assert slugify("my__skill") == "my-skill"


def test_bump_patch():
    assert bump_patch("1.2.3") == "1.2.4"


def test_create_skill_scaffold(temp_repo: Path):
    create_skill(temp_repo, "test-skill", "Does a test thing. Use when testing.")
    skill_md = temp_repo / "skills" / "test-skill" / "SKILL.md"
    manifest = temp_repo / "skills" / "test-skill" / ".skilgraph" / "manifest.json"
    issues_dir = temp_repo / "skills" / "test-skill" / ".skilgraph" / "issues"

    assert skill_md.exists()
    assert manifest.exists()
    assert issues_dir.is_dir()

    sync_registry_from_disk(temp_repo)
    skills = list_skills(temp_repo)
    assert any(s["name"] == "test-skill" for s in skills)


def test_sync_registry_prunes_stale_entries(temp_repo: Path):
    create_skill(temp_repo, "keep-skill", "Registry prune keep skill for sync test.")
    sync_registry_from_disk(temp_repo)
    skill_dir = temp_repo / "skills" / "stale-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        "---\nname: stale-skill\ndescription: stale\n---\n", encoding="utf-8"
    )
    sync_registry_from_disk(temp_repo)
    assert any(s["name"] == "stale-skill" for s in list_skills(temp_repo))

    import shutil

    shutil.rmtree(skill_dir)
    sync_registry_from_disk(temp_repo)
    names = {s["name"] for s in list_skills(temp_repo)}
    assert "stale-skill" not in names
    assert "keep-skill" in names


def test_log_and_resolve_issue(temp_repo: Path):
    create_skill(temp_repo, "log-test", "Log test skill for unit tests.")
    sync_registry_from_disk(temp_repo)

    issue = log_issue(temp_repo, "log-test", "gap", "Missing validation step", wrapper="cursor")
    assert issue["id"].startswith("ISS-")
    assert issue["status"] == "open"

    open_issues = list_issues(temp_repo, "log-test", status="open")
    assert len(open_issues) == 1

    resolve_issue(
        temp_repo, "log-test", issue["id"], action="reference_add", notes="Added validate.md"
    )
    resolved = list_issues(temp_repo, "log-test", status="resolved")
    assert len(resolved) == 1


def test_review_recommends_revision_at_threshold(temp_repo: Path):
    create_skill(temp_repo, "review-test", "Review threshold test skill.")
    sync_registry_from_disk(temp_repo)

    for i in range(3):
        log_issue(temp_repo, "review-test", "gap", f"Gap number {i}")

    report = review_skill(temp_repo, "review-test")
    assert report["recommend_revision"] is True
    assert report["actionable_issues"] == 3


def test_improve_apply_bumps_version_and_resolves(temp_repo: Path):
    create_skill(temp_repo, "improve-test", "Improve workflow test skill.")
    sync_registry_from_disk(temp_repo)

    log_issue(temp_repo, "improve-test", "correction", "Step 2 command wrong")
    log_issue(temp_repo, "improve-test", "gap", "No Windows guidance")

    plan = improve_skill(temp_repo, "improve-test", apply=True)
    assert plan["from_version"] == "0.1.0"
    assert plan["to_version"] == "0.1.1"
    assert len(plan["items"]) == 2

    open_issues = list_issues(temp_repo, "improve-test", status="open")
    assert open_issues == []


def test_record_invocation(temp_repo: Path):
    create_skill(temp_repo, "metrics-test", "Metrics tracking test skill.")
    sync_registry_from_disk(temp_repo)

    record_invocation(temp_repo, "metrics-test")
    record_invocation(temp_repo, "metrics-test")

    from skilgraph.paths import load_manifest

    manifest = load_manifest(temp_repo, "metrics-test")
    assert manifest["metrics"]["invocations"] == 2


def test_validate_skill_passes(temp_repo: Path):
    create_skill(
        temp_repo,
        "valid-skill",
        "A well-formed skill for validation tests. Use when validating.",
    )
    report = validate_skill(temp_repo, "valid-skill")
    assert report.ok
    assert not report.errors


def test_validate_catches_name_mismatch(temp_repo: Path):
    create_skill(temp_repo, "name-test", "Name mismatch validation test skill here.")
    skill_md = temp_repo / "skills" / "name-test" / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8").replace("name: name-test", "name: wrong-name")
    skill_md.write_text(text, encoding="utf-8")

    report = validate_skill(temp_repo, "name-test")
    assert not report.ok
    assert any(f.code == "NAME_MISMATCH" for f in report.errors)


def test_validate_repo_on_main_repo(instance_root: Path):
    report = validate_repo(instance_root)
    assert report.ok, [f.format() for f in report.errors]


def test_parse_frontmatter_with_metadata(instance_root: Path):
    skill_md = instance_root / "skills" / "skilgraph" / "SKILL.md"
    meta = parse_frontmatter(skill_md)
    assert meta.get("name") == "skilgraph"
    assert "skill" in meta.get("description", "").lower()
