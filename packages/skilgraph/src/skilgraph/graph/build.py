from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from skilgraph.graph.store import graph_exists, load_manifest, save_graph, save_manifest
from skilgraph.issues import list_issues
from skilgraph.paths import load_manifest as load_skill_manifest
from skilgraph.paths import parse_frontmatter, skill_dir, utc_now
from skilgraph.registry import get_skill, sync_registry_from_disk

REF_LINK_PATTERN = re.compile(r"\[([^\]]+)\]\((references/[^)]+)\)")
HEADING_PATTERN = re.compile(r"^#{1,3}\s+(.+)$", re.MULTILINE)
WORD_PATTERN = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> set[str]:
    return set(WORD_PATTERN.findall(text.lower()))


def _file_fingerprint(path: Path) -> str:
    stat = path.stat()
    digest = hashlib.sha256()
    digest.update(str(stat.st_mtime_ns).encode())
    digest.update(str(stat.st_size).encode())
    return digest.hexdigest()[:16]


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _collect_skill_nodes(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    fingerprints: dict[str, str] = {}

    sync_registry_from_disk(root)
    skills_root = root / "skills"
    if not skills_root.is_dir():
        return nodes, edges, fingerprints

    skill_names = sorted(
        p.name for p in skills_root.iterdir() if p.is_dir() and (p / "SKILL.md").exists()
    )
    tag_map: dict[str, list[str]] = {}

    for name in skill_names:
        base = skill_dir(root, name)
        skill_md = base / "SKILL.md"
        body = skill_md.read_text(encoding="utf-8")
        frontmatter = parse_frontmatter(skill_md)
        fingerprints[str(skill_md.relative_to(root)).replace("\\", "/")] = _file_fingerprint(skill_md)

        manifest_path = base / ".skilgraph" / "manifest.json"
        version = "0.1.0"
        entry = get_skill(root, name)
        tags = entry.get("tags", []) if entry else []
        if manifest_path.exists():
            manifest = load_skill_manifest(root, name)
            version = manifest.get("version", version)

        skill_id = f"skill:{name}"
        desc = frontmatter.get("description", "")
        nodes.append(
            {
                "id": skill_id,
                "type": "skill",
                "label": name,
                "description": desc,
                "version": version,
                "tags": tags,
                "source": f"skills/{name}/SKILL.md",
                "tokens_estimate": _estimate_tokens(body),
                "keywords": sorted(_tokenize(f"{name} {desc}")),
            }
        )
        tag_map[name] = tags

        for match in REF_LINK_PATTERN.finditer(body):
            link_label, ref_rel = match.group(1), match.group(2)
            ref_path = base / ref_rel
            if not ref_path.exists():
                continue
            ref_id = f"ref:{name}/{ref_rel.replace('references/', '')}"
            ref_text = ref_path.read_text(encoding="utf-8")
            rel = str(ref_path.relative_to(root)).replace("\\", "/")
            fingerprints[rel] = _file_fingerprint(ref_path)

            nodes.append(
                {
                    "id": ref_id,
                    "type": "reference",
                    "label": link_label or ref_path.stem,
                    "description": ref_text.splitlines()[0][:200] if ref_text else "",
                    "source": rel,
                    "tokens_estimate": _estimate_tokens(ref_text),
                    "keywords": sorted(_tokenize(f"{link_label} {ref_text[:500]}")),
                }
            )
            edges.append(
                {
                    "source": skill_id,
                    "target": ref_id,
                    "type": "has_reference",
                    "confidence": "EXTRACTED",
                }
            )

        for heading in HEADING_PATTERN.findall(body):
            section_id = f"section:{name}#{heading.lower().replace(' ', '-')}"
            nodes.append(
                {
                    "id": section_id,
                    "type": "section",
                    "label": heading,
                    "description": f"Section in {name} skill",
                    "source": f"skills/{name}/SKILL.md",
                    "tokens_estimate": 50,
                    "keywords": sorted(_tokenize(heading)),
                }
            )
            edges.append(
                {
                    "source": skill_id,
                    "target": section_id,
                    "type": "has_section",
                    "confidence": "EXTRACTED",
                }
            )

        for issue in list_issues(root, name):
            issue_id = f"issue:{issue['id']}"
            nodes.append(
                {
                    "id": issue_id,
                    "type": "issue",
                    "label": issue["id"],
                    "description": issue.get("summary", ""),
                    "source": f"skills/{name}/.skilgraph/issues/{issue['id']}.json",
                    "status": issue.get("status", "open"),
                    "issue_type": issue.get("type", "gap"),
                    "tokens_estimate": _estimate_tokens(issue.get("summary", "")),
                    "keywords": sorted(_tokenize(f"{issue.get('type', '')} {issue.get('summary', '')}")),
                }
            )
            edges.append(
                {
                    "source": issue_id,
                    "target": skill_id,
                    "type": "affects",
                    "confidence": "EXTRACTED",
                }
            )

    # Tag-similarity edges between skills
    names = list(tag_map.keys())
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            shared = set(tag_map[a]) & set(tag_map[b])
            if shared:
                edges.append(
                    {
                        "source": f"skill:{a}",
                        "target": f"skill:{b}",
                        "type": "shared_tags",
                        "confidence": "INFERRED",
                        "tags": sorted(shared),
                    }
                )

    return nodes, edges, fingerprints


def build_skill_graph(root: Path) -> dict[str, Any]:
    nodes, edges, fingerprints = _collect_skill_nodes(root)

    # Deduplicate nodes by id
    by_id: dict[str, dict[str, Any]] = {}
    for node in nodes:
        by_id[node["id"]] = node

    graph = {
        "version": 1,
        "built_at": utc_now(),
        "node_count": len(by_id),
        "edge_count": len(edges),
        "nodes": sorted(by_id.values(), key=lambda n: n["id"]),
        "edges": edges,
    }

    save_graph(root, graph)
    save_manifest(
        root,
        {
            "version": 1,
            "built_at": graph["built_at"],
            "fingerprints": fingerprints,
            "skill_count": sum(1 for n in by_id.values() if n["type"] == "skill"),
        },
    )
    return graph


def rebuild_if_stale(root: Path) -> bool:
    """Rebuild graph if missing or skill files changed. Returns True if rebuilt."""
    if graph_is_stale(root):
        build_skill_graph(root)
        return True
    return False


def graph_is_stale(root: Path) -> bool:
    """True when the graph file is missing or skill fingerprints changed."""
    if not graph_exists(root):
        return True

    manifest = load_manifest(root)
    fingerprints = manifest.get("fingerprints", {})
    _, _, current = _collect_skill_nodes(root)
    return current != fingerprints
