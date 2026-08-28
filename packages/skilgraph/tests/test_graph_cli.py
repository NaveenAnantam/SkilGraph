from __future__ import annotations

from pathlib import Path

from skilgraph.cli import main
from skilgraph.create import create_skill


def test_cli_graph_query(temp_repo: Path):
    create_skill(temp_repo, "query-skill", "Query CLI test skill for graph queries.")
    assert main(["graph", "build", "--root", str(temp_repo)]) == 0
    assert main(["query", "query skill test", "--root", str(temp_repo)]) == 0


def test_cli_graph_export_html(temp_repo: Path):
    create_skill(temp_repo, "viz-skill", "HTML export test skill for graph visualization.")
    assert main(["graph", "build", "--root", str(temp_repo)]) == 0
    assert main(["graph", "export", "html", "--root", str(temp_repo)]) == 0
    html_path = temp_repo / ".skilgraph" / "graph.html"
    assert html_path.is_file()
    content = html_path.read_text(encoding="utf-8")
    assert "SkilGraph Skill Graph" in content
    assert "viz-skill" in content
