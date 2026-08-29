from __future__ import annotations

import re
from collections import deque
from typing import Any

from skilgraph.graph.store import adjacency, load_graph, node_index


def _slug_label(label: str) -> str:
    return re.sub(r"[\s_]+", "-", label.strip().lower())


def _resolve_label(nodes: dict[str, dict[str, Any]], label: str) -> str | None:
    label_lower = label.strip().lower()
    slug = _slug_label(label)

    for node_id, node in nodes.items():
        node_label = node.get("label", "")
        node_label_lower = node_label.lower()
        node_slug = _slug_label(node_label)
        if node_label_lower == label_lower or node_slug == slug:
            return node_id
        if node_id.lower().endswith(f":{label_lower}") or node_id.lower().endswith(f"#{slug}"):
            return node_id

    for node_id, node in nodes.items():
        node_label_lower = node.get("label", "").lower()
        node_slug = _slug_label(node.get("label", ""))
        if label_lower in node_label_lower or slug in node_slug or slug in node_id.lower():
            return node_id
    return None


def shortest_path(root, source: str, target: str) -> dict[str, Any]:
    from pathlib import Path

    graph = load_graph(Path(root))
    nodes = node_index(graph)
    adj = adjacency(graph)

    src_id = source if source in nodes else _resolve_label(nodes, source)
    tgt_id = target if target in nodes else _resolve_label(nodes, target)

    if not src_id or src_id not in nodes:
        raise ValueError(f"Source node not found: {source}")
    if not tgt_id or tgt_id not in nodes:
        raise ValueError(f"Target node not found: {target}")

    if src_id == tgt_id:
        return {"path": [nodes[src_id]], "length": 0}

    prev: dict[str, str | None] = {src_id: None}
    queue: deque[str] = deque([src_id])

    while queue:
        current = queue.popleft()
        if current == tgt_id:
            break
        for neighbor, _ in adj.get(current, []):
            if neighbor not in prev:
                prev[neighbor] = current
                queue.append(neighbor)

    if tgt_id not in prev:
        return {"path": [], "length": -1, "message": f"No path from {source} to {target}"}

    chain: list[str] = []
    cur: str | None = tgt_id
    while cur is not None:
        chain.append(cur)
        cur = prev[cur]
    chain.reverse()

    return {
        "path": [nodes[nid] for nid in chain],
        "length": len(chain) - 1,
    }


def format_path_result(result: dict[str, Any]) -> str:
    if result.get("length", -1) < 0:
        return result.get("message", "No path found.")

    lines = ["# Shortest path", ""]
    for i, node in enumerate(result["path"]):
        prefix = "  " * i
        lines.append(f"{prefix}-> [{node['type']}] {node['label']} ({node.get('source', '')})")
    lines.append("")
    lines.append(f"Hops: {result['length']}")
    return "\n".join(lines)
