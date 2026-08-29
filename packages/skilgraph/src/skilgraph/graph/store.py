from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from skilgraph.paths import load_config, utc_now


def graph_path(root: Path) -> Path:
    config = load_config(root)
    rel = config.get("graph", {}).get("output", ".skilgraph/graph.json")
    path = Path(rel)
    if path.is_absolute():
        return path
    return root / path


def graph_manifest_path(root: Path) -> Path:
    return graph_path(root).parent / "graph-manifest.json"


def load_graph(root: Path) -> dict[str, Any]:
    path = graph_path(root)
    if not path.exists():
        raise FileNotFoundError(
            f"No skill graph at {path}. Run `skilgraph graph build` first."
        )
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Invalid graph JSON at {path}: {exc}") from exc


def save_graph(root: Path, graph: dict[str, Any]) -> Path:
    path = graph_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    graph["updated_at"] = utc_now()
    path.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def graph_exists(root: Path) -> bool:
    return graph_path(root).exists()


def load_manifest(root: Path) -> dict[str, Any]:
    path = graph_manifest_path(root)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Invalid graph manifest JSON at {path}: {exc}") from exc


def save_manifest(root: Path, manifest: dict[str, Any]) -> None:
    path = graph_manifest_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest["updated_at"] = utc_now()
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def node_index(graph: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {node["id"]: node for node in graph.get("nodes", [])}


def adjacency(graph: dict[str, Any]) -> dict[str, list[tuple[str, str]]]:
    """node_id -> [(neighbor_id, edge_type), ...]"""
    adj: dict[str, list[tuple[str, str]]] = {}
    for edge in graph.get("edges", []):
        src = edge["source"]
        tgt = edge["target"]
        etype = edge.get("type", "related")
        adj.setdefault(src, []).append((tgt, etype))
        adj.setdefault(tgt, []).append((src, etype))
    return adj
