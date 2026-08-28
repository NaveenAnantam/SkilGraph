from __future__ import annotations

from pathlib import Path


def test_sync_does_not_remove_unrelated_adapter_skills(temp_repo: Path):
    from skilgraph.adapters import sync_all
    from skilgraph.create import create_skill

    create_skill(temp_repo, "ours", "Our skill for adapter prune test.")
    foreign = temp_repo / ".cursor" / "skills" / "user-skill"
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.mkdir()
    (foreign / "SKILL.md").write_text("# User skill\n", encoding="utf-8")

    sync_all(temp_repo, targets=["cursor"])
    assert foreign.exists()
    assert (temp_repo / ".cursor" / "skills" / "ours").exists()
