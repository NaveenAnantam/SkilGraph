from __future__ import annotations

from pathlib import Path

from skilgraph.cli import main
from skilgraph.create import create_skill


def test_cli_graph_query(temp_repo: Path):
    create_skill(temp_repo, "query-skill", "Query CLI test skill for graph queries.")
    assert main(["graph", "build", "--root", str(temp_repo)]) == 0
    assert main(["query", "query skill test", "--root", str(temp_repo)]) == 0
