from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Any

import yaml

from skilgraph.graph import rebuild_if_stale
from skilgraph.paths import save_manifest, skill_dir, utc_now
from skilgraph.registry import upsert_skill
from skilgraph.schema_validate import bundled_schema_names, read_bundled_schema

SKILL_BODY_TEMPLATE = """# {title}

## When to use

{when_to_use}

## Workflow

{workflow}

## Log improvements

After using this skill, if anything was missing, wrong, or slow:

```bash
skilgraph log {name} --type gap|correction|friction --summary "..."
```

## References

{references}
"""


def _render_skill_md(
    name: str,
    description: str,
    version: str,
    *,
    when_to_use: str,
    workflow: str,
    references: str,
) -> str:
    frontmatter = yaml.safe_dump(
        {
            "name": name,
            "description": description,
            "metadata": {"skilgraph-version": version},
        },
        sort_keys=False,
        allow_unicode=True,
    ).strip()
    title = name.replace("-", " ").title()
    body = SKILL_BODY_TEMPLATE.format(
        title=title,
        when_to_use=when_to_use,
        workflow=workflow,
        name=name,
        references=references,
    )
    return f"---\n{frontmatter}\n---\n\n{body}"


def slugify(name: str) -> str:
    cleaned = name.lower().strip().replace("_", "-")
    parts: list[str] = []
    for char in cleaned:
        if char.isalnum() or char == "-":
            parts.append(char)
        elif parts and parts[-1] != "-":
            parts.append("-")
    slug = "".join(parts).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    if not slug:
        raise ValueError("Skill name must contain alphanumeric characters")
    return slug[:64]


def create_skill(
    root: Path,
    name: str,
    description: str,
    *,
    when_to_use: str | None = None,
    workflow: str | None = None,
    tags: list[str] | None = None,
) -> Path:
    slug = slugify(name)
    target = skill_dir(root, slug)
    if target.exists():
        raise FileExistsError(f"Skill '{slug}' already exists at {target}")

    version = "0.1.0"
    title = slug.replace("-", " ").title()
    when = when_to_use or f"Use when the user asks for help with {title.lower()}."
    flow = (
        workflow
        or textwrap.dedent(
            """
        1. Confirm scope with the user.
        2. Execute the workflow step by step.
        3. Validate the result.
        4. Log any gaps with `skilgraph log`.
        """
        ).strip()
    )

    target.mkdir(parents=True)
    (target / "references").mkdir()
    (target / ".skilgraph" / "issues").mkdir(parents=True)
    skill_md = target / "SKILL.md"
    skill_md.write_text(
        _render_skill_md(
            slug,
            description,
            version,
            when_to_use=when,
            workflow=flow,
            references="- Add reference files under `references/` and link them here.",
        ),
        encoding="utf-8",
    )

    manifest: dict[str, Any] = {
        "name": slug,
        "version": version,
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "changelog": [
            {
                "version": version,
                "date": utc_now(),
                "summary": "Initial skill scaffold",
                "issue_ids": [],
            }
        ],
        "references": [],
        "metrics": {"invocations": 0, "issues_logged": 0, "revisions": 0},
    }
    save_manifest(root, slug, manifest)

    upsert_skill(
        root,
        {
            "name": slug,
            "path": f"skills/{slug}",
            "version": version,
            "description": description,
            "tags": tags or [],
            "status": "draft",
            "open_issues": 0,
        },
    )
    rebuild_if_stale(root)
    return target


def init_repo(root: Path) -> None:
    """Bootstrap a minimal SkilGraph layout in an empty directory."""
    (root / ".skilgraph").mkdir(exist_ok=True)
    (root / ".skilgraph" / "traces").mkdir(exist_ok=True)
    (root / "registry").mkdir(exist_ok=True)
    (root / "skills").mkdir(exist_ok=True)
    (root / "schema").mkdir(exist_ok=True)

    config_path = root / ".skilgraph" / "config.yaml"
    if not config_path.exists():
        config_path.write_text(
            "version: 1\n"
            "registry:\n  path: registry/index.json\n"
            "skills:\n  root: skills\n"
            "graph:\n  output: .skilgraph/graph.json\n"
            "  html_output: .skilgraph/graph.html\n"
            "  auto_rebuild: true\n"
            "  default_query_budget: 1500\n",
            encoding="utf-8",
        )

    registry_path = root / "registry" / "index.json"
    if not registry_path.exists():
        registry_path.write_text(
            json.dumps({"version": 1, "updated_at": utc_now(), "skills": []}, indent=2) + "\n",
            encoding="utf-8",
        )

    schema_dir = root / "schema"
    for schema_name in bundled_schema_names():
        dest = schema_dir / schema_name
        if not dest.exists():
            dest.write_text(read_bundled_schema(schema_name), encoding="utf-8")
