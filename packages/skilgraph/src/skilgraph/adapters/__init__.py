from __future__ import annotations

import json
import os
import shutil
import stat
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AdapterSpec:
    name: str
    project_path: str
    global_path: str
    symlink: bool = True
    extra_files: tuple[str, ...] = ()


class BaseAdapter(ABC):
    spec: AdapterSpec

    @abstractmethod
    def post_sync(self, skill_name: str, target: Path) -> None:
        """Hook for wrapper-specific files after sync (copy mode only)."""


class CursorAdapter(BaseAdapter):
    spec = AdapterSpec(
        name="cursor",
        project_path=".cursor/skills",
        global_path="~/.cursor/skills",
    )

    def post_sync(self, skill_name: str, target: Path) -> None:
        pass


class ClaudeAdapter(BaseAdapter):
    spec = AdapterSpec(
        name="claude",
        project_path=".claude/skills",
        global_path="~/.claude/skills",
    )

    def post_sync(self, skill_name: str, target: Path) -> None:
        pass


class CodexAdapter(BaseAdapter):
    spec = AdapterSpec(
        name="codex",
        project_path=".codex/skills",
        global_path="~/.codex/skills",
        symlink=False,  # copy so agents/openai.yaml stays in adapter tree, not skills/
        extra_files=("agents/openai.yaml",),
    )

    def post_sync(self, skill_name: str, target: Path) -> None:
        agents_dir = target / "agents"
        agents_dir.mkdir(exist_ok=True)
        yaml_path = agents_dir / "openai.yaml"
        if yaml_path.exists():
            return
        display = skill_name.replace("-", " ").title()
        # Codex invokes skills as $skill-name
        default_prompt = f"Use ${skill_name} for this task."
        yaml_path.write_text(
            f"""interface:
  display_name: {json.dumps(display)}
  short_description: "SkilGraph-managed skill"
  default_prompt: {json.dumps(default_prompt)}
""",
            encoding="utf-8",
        )


class OpenCodeAdapter(BaseAdapter):
    spec = AdapterSpec(
        name="opencode",
        project_path=".opencode/skills",
        global_path="~/.config/opencode/skills",
    )

    def post_sync(self, skill_name: str, target: Path) -> None:
        pass


class AgentsAdapter(BaseAdapter):
    """Open Agent Skills standard (.agents/skills) — shared by OpenCode and others."""

    spec = AdapterSpec(
        name="agents",
        project_path=".agents/skills",
        global_path="~/.agents/skills",
    )

    def post_sync(self, skill_name: str, target: Path) -> None:
        pass


ADAPTERS: dict[str, BaseAdapter] = {
    "cursor": CursorAdapter(),
    "claude": ClaudeAdapter(),
    "codex": CodexAdapter(),
    "opencode": OpenCodeAdapter(),
    "agents": AgentsAdapter(),
}


def adapter_project_root(root: Path) -> Path:
    """Directory where wrapper adapter folders (.cursor/skills, etc.) are created."""
    from skilgraph.paths import load_config

    config = load_config(root)
    adapters_cfg = config.get("adapters") or {}
    project_root = adapters_cfg.get("project_root")
    if not project_root:
        return root
    path = Path(project_root)
    if path.is_absolute():
        return path.resolve()
    return (root / path).resolve()


def expand_path(path: str, root: Path) -> Path:
    expanded = Path(os.path.expanduser(path))
    if expanded.is_absolute():
        return expanded
    return root / expanded


def _remove_tree(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
        return
    if not path.is_dir():
        return

    def onerror(func, p, exc_info):  # type: ignore[no-untyped-def]
        os.chmod(p, stat.S_IWRITE)
        func(p)

    shutil.rmtree(path, onerror=onerror)


def _link_or_copy(source: Path, target: Path, *, prefer_symlink: bool) -> str:
    """Return mode used: 'symlink' or 'copy'."""
    if prefer_symlink:
        try:
            target.symlink_to(source.resolve(), target_is_directory=True)
            return "symlink"
        except OSError:
            pass

    shutil.copytree(source, target, dirs_exist_ok=True)
    return "copy"


def _is_stale_skilgraph_symlink(entry: Path, root: Path, skill_names: set[str]) -> bool:
    """True only for symlinks we created that point into this repo's skills/ tree."""
    if entry.name in skill_names or not entry.is_symlink():
        return False
    try:
        resolved = entry.resolve()
        skills_root = (root / "skills").resolve()
        return resolved == (skills_root / entry.name).resolve()
    except OSError:
        return False


def sync_skill(
    root: Path,
    skill_name: str,
    adapter: BaseAdapter,
    *,
    scope: str = "project",
) -> tuple[Path, str]:
    source = root / "skills" / skill_name
    if not source.is_dir():
        raise FileNotFoundError(f"Skill source not found: {source}")

    spec = adapter.spec
    project_root = adapter_project_root(root) if scope == "project" else root
    base = expand_path(spec.project_path if scope == "project" else spec.global_path, project_root)
    target = base / skill_name
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() or target.is_symlink():
        _remove_tree(target)

    mode = _link_or_copy(source, target, prefer_symlink=spec.symlink)
    # Wrapper-specific files must not mutate canonical skills/ when using symlinks.
    if mode == "copy":
        adapter.post_sync(skill_name, target)
    return target, mode


def sync_all(
    root: Path,
    targets: list[str] | None = None,
    *,
    scope: str = "project",
) -> list[tuple[Path, str]]:
    skills_root = root / "skills"
    skill_names = sorted(
        p.name for p in skills_root.iterdir() if p.is_dir() and (p / "SKILL.md").exists()
    )
    skill_name_set = set(skill_names)
    adapter_names = targets or list(ADAPTERS.keys())
    synced: list[tuple[Path, str]] = []

    for adapter_name in adapter_names:
        adapter = ADAPTERS.get(adapter_name)
        if adapter is None:
            raise ValueError(f"Unknown adapter '{adapter_name}'")

        spec = adapter.spec
        project_root = adapter_project_root(root) if scope == "project" else root
        base = expand_path(
            spec.project_path if scope == "project" else spec.global_path, project_root
        )
        if base.is_dir():
            for entry in base.iterdir():
                if _is_stale_skilgraph_symlink(entry, root, skill_name_set):
                    _remove_tree(entry)

        for skill_name in skill_names:
            synced.append(sync_skill(root, skill_name, adapter, scope=scope))

    return synced
