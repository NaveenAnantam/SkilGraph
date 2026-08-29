from __future__ import annotations

from typing import Any

from skilgraph.graph.store import adjacency, load_graph, node_index


def explain_node(root, label: str) -> dict[str, Any]:
    from pathlib import Path

    graph = load_graph(Path(root))
    nodes = node_index(graph)
    adj = adjacency(graph)

    node_id = label if label in nodes else None
    if not node_id:
        label_lower = label.lower()
        for nid, node in nodes.items():
            if node.get("label", "").lower() == label_lower or nid.lower().endswith(
                f":{label_lower}"
            ):
                node_id = nid
                break

    if not node_id or node_id not in nodes:
        raise ValueError(f"Node not found: {label}")

    node = nodes[node_id]
    neighbors = []
    for neighbor_id, edge_type in adj.get(node_id, []):
        n = nodes.get(neighbor_id)
        if n:
            neighbors.append({"edge": edge_type, **n})

    return {"node": node, "neighbors": neighbors}


def format_explain_result(result: dict[str, Any]) -> str:
    node = result["node"]
    lines = [
        f"# {node['label']}",
        f"Type: {node.get('type')} | Source: {node.get('source', '')}",
        "",
        node.get("description", ""),
        "",
        "## Connected nodes",
    ]
    for neighbor in result["neighbors"][:12]:
        lines.append(
            f"- ({neighbor['edge']}) [{neighbor.get('type')}] {neighbor.get('label')} -> {neighbor.get('source', '')}"
        )
    return "\n".join(lines)
