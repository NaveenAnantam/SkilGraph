from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from skilgraph.graph.store import graph_exists, load_manifest, save_graph, save_manifest
from skilgraph.paths import load_manifest as load_skill_manifest
from skilgraph.paths import parse_frontmatter, skill_dir, utc_now
from skilgraph.registry import get_skill, sync_registry_from_disk

REF_LINK_PATTERN = re.compile(r"\[([^\]]+)\]\((references/[^)]+)\)")
SKILL_LINK_PATTERN = re.compile(r"\[([^\]]*)\]\(skill:([a-z0-9-]+)\)")
HEADING_PATTERN = re.compile(r"^#{1,3}\s+(.+)$", re.MULTILINE)
WORD_PATTERN = re.compile(r"[a-z0-9]+")
KEYWORD_STOP = frozenset(
    {
        "use",
        "when",
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "skill",
        "how",
        "you",
        "your",
        "are",
        "can",
    }
)
MIN_RELATED_KEYWORDS = 2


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


def _skill_tokens(name: str, desc: str, tags: list[str], body: str) -> set[str]:
    raw = _tokenize(f"{name} {desc} {' '.join(tags)} {body[:400]}")
    return {token for token in raw if len(token) > 2 and token not in KEYWORD_STOP}


def _append_edge(
    edges: list[dict[str, Any]], seen: set[tuple[str, str, str]], edge: dict[str, Any]
) -> None:
    source = edge["source"]
    target = edge["target"]
    etype = edge["type"]
    if source > target and etype in {"shared_tags", "related_keywords", "co_target"}:
        source, target = target, source
    key = (source, target, etype)
    if key in seen:
        return
    seen.add(key)
    edges.append({**edge, "source": source, "target": target})


def _link_skills(
    root: Path,
    skill_names: list[str],
    tag_map: dict[str, list[str]],
    keyword_map: dict[str, set[str]],
    manifest_related: dict[str, list[str]],
    explicit_links: list[tuple[str, str]],
    edges: list[dict[str, Any]],
    seen: set[tuple[str, str, str]],
) -> None:
    name_set = set(skill_names)

    for source, target in explicit_links:
        if target in name_set:
            _append_edge(
                edges,
                seen,
                {
                    "source": f"skill:{source}",
                    "target": f"skill:{target}",
                    "type": "uses_skill",
                    "confidence": "EXTRACTED",
                },
            )

    for source, related in manifest_related.items():
        for target in related:
            if target in name_set and target != source:
                _append_edge(
                    edges,
                    seen,
                    {
                        "source": f"skill:{source}",
                        "target": f"skill:{target}",
                        "type": "related_skill",
                        "confidence": "DECLARED",
                    },
                )

    names = list(skill_names)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            shared_tags = set(tag_map.get(a, [])) & set(tag_map.get(b, []))
            if shared_tags:
                _append_edge(
                    edges,
                    seen,
                    {
                        "source": f"skill:{a}",
                        "target": f"skill:{b}",
                        "type": "shared_tags",
                        "confidence": "INFERRED",
                        "tags": sorted(shared_tags),
                    },
                )

            shared_keywords = keyword_map.get(a, set()) & keyword_map.get(b, set())
            if len(shared_keywords) >= MIN_RELATED_KEYWORDS:
                _append_edge(
                    edges,
                    seen,
                    {
                        "source": f"skill:{a}",
                        "target": f"skill:{b}",
                        "type": "related_keywords",
                        "confidence": "INFERRED",
                        "keywords": sorted(shared_keywords),
                    },
                )

    try:
        from skilgraph.trace import list_traces

        by_target: dict[str, set[str]] = {}
        for trace in list_traces(root):
            target = trace.get("target")
            skill = trace.get("skill")
            if target and skill in name_set:
                by_target.setdefault(target.replace("\\", "/"), set()).add(skill)

        for skills in by_target.values():
            ordered = sorted(skills)
            for i, a in enumerate(ordered):
                for b in ordered[i + 1 :]:
                    _append_edge(
                        edges,
                        seen,
                        {
                            "source": f"skill:{a}",
                            "target": f"skill:{b}",
                            "type": "co_target",
                            "confidence": "INFERRED",
                        },
                    )
    except OSError:
        pass


def _collect_skill_nodes(
    root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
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
    keyword_map: dict[str, set[str]] = {}
    manifest_related: dict[str, list[str]] = {}
    explicit_links: list[tuple[str, str]] = []
    edge_seen: set[tuple[str, str, str]] = set()

    for name in skill_names:
        base = skill_dir(root, name)
        skill_md = base / "SKILL.md"
        body = skill_md.read_text(encoding="utf-8")
        frontmatter = parse_frontmatter(skill_md)
        fingerprints[str(skill_md.relative_to(root)).replace("\\", "/")] = _file_fingerprint(
            skill_md
        )

        manifest_path = base / ".skilgraph" / "manifest.json"
        version = "0.1.0"
        entry = get_skill(root, name)
        tags = entry.get("tags", []) if entry else []
        if manifest_path.exists():
            manifest = load_skill_manifest(root, name)
            version = manifest.get("version", version)
            related = manifest.get("related_skills", [])
            if isinstance(related, list):
                manifest_related[name] = [str(item) for item in related if isinstance(item, str)]
            manifest_rel = str(manifest_path.relative_to(root)).replace("\\", "/")
            fingerprints[manifest_rel] = _file_fingerprint(manifest_path)

        skill_id = f"skill:{name}"
        desc = frontmatter.get("description", "")
        keyword_map[name] = _skill_tokens(name, desc, tags, body)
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

        for match in SKILL_LINK_PATTERN.finditer(body):
            target_skill = match.group(2).strip()
            explicit_links.append((name, target_skill))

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
            edge_seen.add((skill_id, ref_id, "has_reference"))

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
            edge_seen.add((skill_id, section_id, "has_section"))

        from skilgraph.issues import list_issues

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
                    "keywords": sorted(
                        _tokenize(f"{issue.get('type', '')} {issue.get('summary', '')}")
                    ),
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
            edge_seen.add((issue_id, skill_id, "affects"))

    _link_skills(
        root,
        skill_names,
        tag_map,
        keyword_map,
        manifest_related,
        explicit_links,
        edges,
        edge_seen,
    )

    traces_root = root / ".skilgraph" / "traces"
    if traces_root.is_dir():
        for trace_path in sorted(traces_root.glob("TRC-*.json")):
            rel = str(trace_path.relative_to(root)).replace("\\", "/")
            fingerprints[rel] = _file_fingerprint(trace_path)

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
