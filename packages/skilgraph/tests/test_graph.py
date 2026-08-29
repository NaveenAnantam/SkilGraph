from __future__ import annotations

from pathlib import Path

from skilgraph.graph.build import build_skill_graph, rebuild_if_stale
from skilgraph.graph.explain import explain_node
from skilgraph.graph.export_html import default_html_path, export_graph_html
from skilgraph.graph.path import shortest_path
from skilgraph.graph.query import query_graph
from skilgraph.graph.store import graph_exists


def test_build_skill_graph(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "alpha", "Alpha skill for graph tests. Use when testing alpha.")
    create_skill(temp_repo, "beta", "Beta skill for graph tests. Use when testing beta.")

    graph = build_skill_graph(temp_repo)
    assert graph["node_count"] >= 2
    assert graph_exists(temp_repo)


def test_query_returns_relevant_hits(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "deploy", "Deploy to staging with checks. Use when deploying.")
    build_skill_graph(temp_repo)

    result = query_graph(temp_repo, "how do I deploy to staging", budget=2000)
    assert result["hits"]
    assert any("deploy" in hit["label"].lower() for hit in result["hits"])


def test_path_between_skill_and_section(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "path-test", "Path test skill. Use when testing paths.")
    build_skill_graph(temp_repo)

    result = shortest_path(temp_repo, "path-test", "Workflow")
    assert result["length"] >= 0
    assert len(result["path"]) >= 1


def test_explain_node(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "explain-me", "Explain node test skill.")
    build_skill_graph(temp_repo)

    result = explain_node(temp_repo, "explain-me")
    assert result["node"]["label"] == "explain-me"
    assert isinstance(result["neighbors"], list)


def test_rebuild_if_stale_detects_changes(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "stale-test", "Stale detection skill.")
    build_skill_graph(temp_repo)
    assert rebuild_if_stale(temp_repo) is False

    skill_md = temp_repo / "skills" / "stale-test" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8") + "\n## New section\n", encoding="utf-8"
    )
    assert rebuild_if_stale(temp_repo) is True


def test_query_finds_improvement_context(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(
        temp_repo,
        "improve-docs",
        "Improve skills from logged issues. Use when logging or reviewing skill improvements.",
    )
    ref_dir = temp_repo / "skills" / "improve-docs" / "references"
    ref_dir.mkdir(exist_ok=True)
    (ref_dir / "improvement-loop.md").write_text(
        "# Improvement loop\n\nLog issues with `skilgraph log`.\n",
        encoding="utf-8",
    )
    skill_md = temp_repo / "skills" / "improve-docs" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8")
        + "\nSee [references/improvement-loop.md](references/improvement-loop.md).\n",
        encoding="utf-8",
    )

    build_skill_graph(temp_repo)
    result = query_graph(temp_repo, "how do I log a skill improvement issue", budget=2000)
    assert result["hits"]
    hint = result["answer_hint"].lower()
    assert "improvement" in hint or "log" in hint


def test_query_returns_pointer_when_file_exceeds_load_budget(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(
        temp_repo,
        "website-styles",
        "Website style specimens and dashboard patterns for professional UI.",
    )
    ref_dir = temp_repo / "skills" / "website-styles" / "references"
    ref_dir.mkdir(exist_ok=True)
    body = "# Professional dashboard\n\n" + ("KPI hierarchy and tabular nums. " * 400)
    (ref_dir / "professional-dashboard.md").write_text(body, encoding="utf-8")
    skill_md = temp_repo / "skills" / "website-styles" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8")
        + "\nSee [Professional dashboard](references/professional-dashboard.md).\n",
        encoding="utf-8",
    )
    build_skill_graph(temp_repo)

    result = query_graph(temp_repo, "professional dashboard", budget=1200)
    assert result["hits"], "query must return routing hits even when file load exceeds budget"
    assert any("professional-dashboard" in (hit.get("source") or "") for hit in result["hits"])
    top = result["hits"][0]
    assert top["load_estimate"] > 1200
    assert top["load_fits_budget"] is False
    assert "over budget" in result["answer_hint"].lower()


def test_rebuild_if_stale_on_related_skills_change(temp_repo: Path):
    from skilgraph.create import create_skill
    from skilgraph.paths import load_manifest, save_manifest

    create_skill(temp_repo, "link-a", "Link A skill for stale manifest related_skills test.")
    create_skill(temp_repo, "link-b", "Link B skill for stale manifest related_skills test.")
    build_skill_graph(temp_repo)
    assert rebuild_if_stale(temp_repo) is False

    manifest = load_manifest(temp_repo, "link-a")
    manifest["related_skills"] = ["link-b"]
    save_manifest(temp_repo, "link-a", manifest)
    assert rebuild_if_stale(temp_repo) is True


def test_rebuild_if_stale_on_new_impact_trace(temp_repo: Path):
    from skilgraph.create import create_skill
    from skilgraph.trace import record_use

    create_skill(temp_repo, "trace-stale", "Trace stale detection skill for graph rebuild.")
    build_skill_graph(temp_repo)
    assert rebuild_if_stale(temp_repo) is False

    record_use(temp_repo, "trace-stale", target="pages/demo.html", outcome="added")
    assert rebuild_if_stale(temp_repo) is True


def test_skill_interlinks(temp_repo: Path):
    from skilgraph.create import create_skill
    from skilgraph.paths import load_manifest, save_manifest
    from skilgraph.trace import record_use

    create_skill(
        temp_repo,
        "build-pwa",
        "PWA installable offline service worker pages for the web project.",
    )
    create_skill(
        temp_repo,
        "website-styles",
        "Multi-page website visual styles layouts for web project pages.",
    )
    skill_md = temp_repo / "skills" / "build-pwa" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8")
        + "\nPair with [website-styles](skill:website-styles) for page layout.\n",
        encoding="utf-8",
    )
    manifest = load_manifest(temp_repo, "website-styles")
    manifest["related_skills"] = ["build-pwa"]
    save_manifest(temp_repo, "website-styles", manifest)
    record_use(temp_repo, "build-pwa", target="pages/pwa-test.html", outcome="added")
    record_use(temp_repo, "website-styles", target="pages/pwa-test.html", outcome="improved")

    graph = build_skill_graph(temp_repo)
    skill_edges = [
        e
        for e in graph["edges"]
        if e["type"] in {"uses_skill", "related_skill", "co_target", "related_keywords"}
    ]
    assert skill_edges, "expected cross-skill edges"
    types = {e["type"] for e in skill_edges}
    assert "uses_skill" in types
    assert "related_skill" in types
    assert "co_target" in types


def test_path_resolves_spaced_section_label(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "loop-skill", "Loop path resolution test skill.")
    skill_md = temp_repo / "skills" / "loop-skill" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8") + "\n## Improvement loop\n\nSteps here.\n",
        encoding="utf-8",
    )
    build_skill_graph(temp_repo)

    result = shortest_path(temp_repo, "loop-skill", "improvement loop")
    assert result["length"] >= 0
    assert any("Improvement loop" in node.get("label", "") for node in result["path"])


def test_export_graph_html(temp_repo: Path):
    from skilgraph.create import create_skill

    create_skill(temp_repo, "html-viz", "HTML export unit test skill.")
    build_skill_graph(temp_repo)

    out = export_graph_html(temp_repo)
    assert out == default_html_path(temp_repo)
    assert out.is_file()
    content = out.read_text(encoding="utf-8")
    assert 'id="graph-data"' in content
    assert "html-viz" in content
    assert '"type":"skill"' in content.replace(" ", "")
