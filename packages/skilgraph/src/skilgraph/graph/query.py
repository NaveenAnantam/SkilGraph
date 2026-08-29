from __future__ import annotations

import re
from typing import Any

from skilgraph.graph.store import adjacency, load_graph, node_index

WORD_PATTERN = re.compile(r"[a-z0-9]+")
ROUTING_COST = 80  # tokens for a pointer hit in the query result (not full file load)


def _tokens(text: str) -> set[str]:
    return set(WORD_PATTERN.findall(text.lower()))


def _score_node(node: dict[str, Any], question_tokens: set[str]) -> float:
    if not question_tokens:
        return 0.0
    node_tokens = set(node.get("keywords", []))
    if not node_tokens:
        node_tokens = _tokens(
            f"{node.get('label', '')} {node.get('description', '')} {node.get('type', '')}"
        )
    overlap = question_tokens & node_tokens
    if not overlap:
        return 0.0
    return len(overlap) / len(question_tokens)


def query_graph(
    root,
    question: str,
    *,
    budget: int = 1500,
    max_hops: int = 2,
) -> dict[str, Any]:
    """BFS query over the skill graph with a token budget."""
    from pathlib import Path

    root = Path(root)
    graph = load_graph(root)
    nodes = node_index(graph)
    adj = adjacency(graph)
    q_tokens = _tokens(question)

    ranked = sorted(
        nodes.values(),
        key=lambda n: _score_node(n, q_tokens),
        reverse=True,
    )
    seeds = [n for n in ranked if _score_node(n, q_tokens) > 0][:5]
    if not seeds and ranked:
        seeds = ranked[:3]

    visited: set[str] = set()
    queue: list[tuple[str, int]] = [(s["id"], 0) for s in seeds]
    hits: list[dict[str, Any]] = []
    tokens_used = 0

    while queue and tokens_used < budget:
        node_id, depth = queue.pop(0)
        if node_id in visited or depth > max_hops:
            continue
        visited.add(node_id)

        node = nodes.get(node_id)
        if not node:
            continue

        snippet = {
            "id": node_id,
            "type": node.get("type"),
            "label": node.get("label"),
            "description": node.get("description", ""),
            "source": node.get("source"),
            "score": round(_score_node(node, q_tokens), 3),
            "depth": depth,
            "load_estimate": max(50, node.get("tokens_estimate", 100)),
        }
        routing_cost = ROUTING_COST
        load_estimate = snippet["load_estimate"]
        snippet["load_fits_budget"] = tokens_used + routing_cost + load_estimate <= budget

        if tokens_used + routing_cost > budget:
            break

        hits.append(snippet)
        tokens_used += routing_cost

        for neighbor, _edge_type in adj.get(node_id, []):
            if neighbor not in visited:
                queue.append((neighbor, depth + 1))

    return {
        "question": question,
        "budget": budget,
        "tokens_used": tokens_used,
        "hits": hits,
        "answer_hint": _compose_hint(hits, question, budget),
    }


def _compose_hint(hits: list[dict[str, Any]], question: str, budget: int) -> str:
    if not hits:
        return (
            "No matching skill graph nodes. Try `skilgraph graph build`, broaden the question, "
            "or use `skilgraph path <skill> \"<topic>\"`."
        )

    lines = [f"Relevant context for: {question}", ""]
    for hit in hits[:8]:
        load_note = ""
        if not hit.get("load_fits_budget", True):
            load_note = f" (~{hit['load_estimate']} tokens — over budget; load source directly or raise --budget)"
        lines.append(
            f"- [{hit['type']}] {hit['label']} (source: {hit['source']}){load_note}"
        )
        if hit.get("description"):
            lines.append(f"  {hit['description'][:200]}")
    lines.append("")
    lines.append("Load only the listed source files - do not read entire skills/ tree.")
    if hits and not hits[0].get("load_fits_budget", True):
        top = hits[0]
        lines.append(
            f"Top match needs ~{top['load_estimate']} tokens; current budget {budget}. "
            f"Try `--budget {top['load_estimate'] + 200}` or read `{top['source']}` directly."
        )
    return "\n".join(lines)


def format_query_result(result: dict[str, Any]) -> str:
    lines = [
        f"# Query: {result['question']}",
        f"Budget: {result['budget']} tokens | Used: ~{result['tokens_used']}",
        "",
        result["answer_hint"],
    ]
    return "\n".join(lines)
