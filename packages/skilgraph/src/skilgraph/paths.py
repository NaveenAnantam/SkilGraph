from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        resolved = _resolve_repo_root(candidate)
        if resolved is not None:
            return resolved
    raise FileNotFoundError(
        "SkilGraph repo not found. Run from a SkilGraph project or use `skilgraph init`."
    )


def _resolve_repo_root(candidate: Path) -> Path | None:
    """Return a SkilGraph instance root at candidate or candidate/instance (monorepo layout)."""
    if (candidate / ".skilgraph" / "config.yaml").exists():
        return candidate
    if (candidate / "registry" / "index.json").exists() and (candidate / "skills").is_dir():
        return candidate

    nested = candidate / "instance"
    if (nested / ".skilgraph" / "config.yaml").exists():
        return nested
    if (nested / "registry" / "index.json").exists() and (nested / "skills").is_dir():
        return nested
    return None


def load_config(root: Path) -> dict[str, Any]:
    config_path = root / ".skilgraph" / "config.yaml"
    if not config_path.exists():
        return {}
    with config_path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_registry(root: Path) -> dict[str, Any]:
    registry_path = root / "registry" / "index.json"
    if not registry_path.exists():
        raise FileNotFoundError(
            f"Registry not found at {registry_path}. Run `skilgraph init` to bootstrap a repo."
        )
    try:
        with registry_path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid registry JSON at {registry_path}: {exc}") from exc


def save_registry(root: Path, registry: dict[str, Any]) -> None:
    registry["updated_at"] = utc_now()
    registry_path = root / "registry" / "index.json"
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    with registry_path.open("w", encoding="utf-8") as handle:
        json.dump(registry, handle, indent=2)
        handle.write("\n")


def skill_dir(root: Path, name: str) -> Path:
    return root / "skills" / name


def skill_manifest_path(root: Path, name: str) -> Path:
    return skill_dir(root, name) / ".skilgraph" / "manifest.json"


def skill_issues_dir(root: Path, name: str) -> Path:
    return skill_dir(root, name) / ".skilgraph" / "issues"


def load_manifest(root: Path, name: str) -> dict[str, Any]:
    path = skill_manifest_path(root, name)
    if not path.exists():
        raise FileNotFoundError(f"No manifest for skill '{name}' at {path}")
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def save_manifest(root: Path, name: str, manifest: dict[str, Any]) -> None:
    path = skill_manifest_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest["updated_at"] = utc_now()
    with path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")


def next_issue_id(issues_dir: Path) -> str:
    issues_dir.mkdir(parents=True, exist_ok=True)
    max_num = 0
    for path in issues_dir.glob("ISS-*.json"):
        try:
            num = int(path.stem.split("-", 1)[1])
        except (IndexError, ValueError):
            continue
        max_num = max(max_num, num)
    return f"ISS-{max_num + 1:04d}"


def bump_patch(version: str) -> str:
    major, minor, patch = (int(part) for part in version.split("."))
    return f"{major}.{minor}.{patch + 1}"


def parse_frontmatter(skill_md: Path) -> dict[str, str]:
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}

    block = parts[1]
    try:
        parsed = yaml.safe_load(block)
        if isinstance(parsed, dict):
            flat: dict[str, str] = {}
            for key, value in parsed.items():
                if isinstance(value, str):
                    flat[str(key)] = value
                elif value is not None and not isinstance(value, (dict, list)):
                    flat[str(key)] = str(value)
            return flat
    except yaml.YAMLError:
        pass

    meta: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta
