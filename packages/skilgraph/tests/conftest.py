"""Shared pytest fixtures for SkilGraph tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
INSTANCE_ROOT = REPO_ROOT / "instance"


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def instance_root() -> Path:
    return INSTANCE_ROOT


@pytest.fixture
def temp_repo(tmp_path: Path) -> Path:
    """Minimal SkilGraph repo for isolated CLI tests."""
    (tmp_path / ".skilgraph").mkdir()
    (tmp_path / "registry").mkdir()
    (tmp_path / "skills").mkdir()

    config = INSTANCE_ROOT / ".skilgraph" / "config.yaml"
    dest_config = tmp_path / ".skilgraph" / "config.yaml"
    if config.exists():
        dest_config.write_text("version: 1\n", encoding="utf-8")
    else:
        dest_config.write_text("version: 1\n", encoding="utf-8")

    (tmp_path / "registry" / "index.json").write_text(
        json.dumps({"version": 1, "updated_at": "2026-01-01T00:00:00Z", "skills": []}) + "\n",
        encoding="utf-8",
    )
    return tmp_path
