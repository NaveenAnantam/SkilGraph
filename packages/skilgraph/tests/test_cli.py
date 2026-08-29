from __future__ import annotations

from pathlib import Path

from skilgraph.adapters import ADAPTERS, sync_all, sync_skill
from skilgraph.cli import main
from skilgraph.create import create_skill


def test_cli_create_and_list(temp_repo: Path):
    code = main(
        [
            "create",
            "cli-skill",
            "--description",
            "CLI integration test skill.",
            "--root",
            str(temp_repo),
        ]
    )
    assert code == 0

    code = main(["list", "--root", str(temp_repo), "--verbose"])
    assert code == 0


def test_cli_validate_temp_repo(temp_repo: Path):
    create_skill(temp_repo, "validate-me", "Validate me in CLI tests. Use when testing validate.")
    code = main(["validate", "--root", str(temp_repo)])
    assert code == 0


def test_cli_doctor_temp_repo(temp_repo: Path):
    create_skill(temp_repo, "doctor-me", "Doctor check test skill for CLI integration.")
    code = main(["doctor", "--root", str(temp_repo)])
    assert code == 0


def test_sync_all_adapters(temp_repo: Path):
    create_skill(temp_repo, "sync-test", "Sync adapter test skill for all wrappers.")
    synced = sync_all(temp_repo, targets=["cursor", "agents"])
    assert len(synced) == 2
    for path, mode in synced:
        assert path.exists()
        assert mode in {"symlink", "copy"}
        assert (path / "SKILL.md").exists()


def test_sync_codex_generates_openai_yaml(temp_repo: Path):
    create_skill(temp_repo, "codex-test", "Codex adapter yaml generation test skill.")
    adapter = ADAPTERS["codex"]
    target, _mode = sync_skill(temp_repo, "codex-test", adapter)
    assert (target / "agents" / "openai.yaml").exists()
