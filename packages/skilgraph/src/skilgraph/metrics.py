from __future__ import annotations

from pathlib import Path

from skilgraph.paths import load_manifest, save_manifest
from skilgraph.registry import get_skill, sync_registry_from_disk


def record_invocation(root: Path, skill: str) -> None:
    """Increment invocation counter when a skill is used."""
    if get_skill(root, skill) is None:
        raise ValueError(f"Skill '{skill}' not found in registry")

    manifest = load_manifest(root, skill)
    manifest.setdefault("metrics", {})
    manifest["metrics"]["invocations"] = manifest["metrics"].get("invocations", 0) + 1
    save_manifest(root, skill, manifest)
    sync_registry_from_disk(root)
