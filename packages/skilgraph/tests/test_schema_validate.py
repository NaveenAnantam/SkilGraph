from __future__ import annotations

import json
from pathlib import Path

import pytest

from skilgraph.schema_validate import (
    bundled_schema_names,
    read_bundled_schema,
    validate_instance,
)


def test_bundled_schema_names_complete() -> None:
    names = bundled_schema_names()
    assert "registry.schema.json" in names
    assert len(names) == 4


def test_read_bundled_schema_roundtrip() -> None:
    text = read_bundled_schema("registry.schema.json")
    data = json.loads(text)
    assert data["title"] == "SkilGraph Registry"


def test_validate_registry_accepts_minimal() -> None:
    instance = {
        "version": 1,
        "skills": [
            {
                "name": "demo",
                "path": "skills/demo",
                "version": "1.0.0",
                "description": "Demo skill for tests",
            }
        ],
    }
    assert validate_instance(instance, "registry.schema.json") == []


def test_validate_registry_rejects_bad_version() -> None:
    instance = {
        "version": 1,
        "skills": [{"name": "x", "path": "p", "version": "bad", "description": "d"}],
    }
    errors = validate_instance(instance, "registry.schema.json")
    assert errors
    assert any("version" in err for err in errors)


def test_validate_issue_requires_id_pattern() -> None:
    issue = {
        "id": "ISS-0001",
        "skill": "demo",
        "skill_version": "1.0.0",
        "type": "gap",
        "summary": "Missing step",
        "status": "open",
        "created_at": "2026-01-01T00:00:00Z",
    }
    assert validate_instance(issue, "issue.schema.json") == []


def test_repo_and_package_schemas_match(instance_root: Path) -> None:
    instance_schema = instance_root / "schema"
    pkg_schema = instance_root.parent / "packages" / "skilgraph" / "src" / "skilgraph" / "schemas"
    for name in bundled_schema_names():
        assert (instance_schema / name).read_text(encoding="utf-8") == read_bundled_schema(name)
        assert (pkg_schema / name).exists()


@pytest.fixture
def instance_root() -> Path:
    return Path(__file__).resolve().parents[3] / "instance"
