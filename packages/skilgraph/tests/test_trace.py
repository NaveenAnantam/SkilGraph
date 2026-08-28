from __future__ import annotations

from pathlib import Path

from skilgraph.cli import main
from skilgraph.create import create_skill
from skilgraph.metrics import record_invocation
from skilgraph.trace import list_traces, record_use, summarize_impact


def test_record_use_increments_invocations(temp_repo: Path):
    create_skill(temp_repo, "trace-skill", "Trace test skill for invocation counting.")
    record_use(temp_repo, "trace-skill")
    from skilgraph.paths import load_manifest

    manifest = load_manifest(temp_repo, "trace-skill")
    assert manifest["metrics"]["invocations"] == 1


def test_record_use_with_target_writes_trace(temp_repo: Path):
    create_skill(temp_repo, "dash-skill", "Dashboard layout skill for impact tracing.")
    trace = record_use(
        temp_repo,
        "dash-skill",
        target="pages/dashboard.html",
        reference="references/professional-dashboard.md",
        outcome="improved",
        summary="Applied KPI hierarchy and tabular nums",
        method="query",
        query_budget=1500,
        files_loaded=2,
        tokens_saved=12000,
        wrapper="cursor",
    )
    assert trace["id"].startswith("TRC-")
    assert trace["target"] == "pages/dashboard.html"
    assert trace["outcome"] == "improved"
    assert trace["context"]["tokens_saved_estimate"] == 12000

    traces = list_traces(temp_repo)
    assert len(traces) == 1


def test_summarize_impact_groups_by_target_and_outcome(temp_repo: Path):
    create_skill(temp_repo, "a-skill", "Skill A for impact summary tests.")
    create_skill(temp_repo, "b-skill", "Skill B for impact summary tests.")
    record_use(temp_repo, "a-skill", target="pages/a.html", outcome="improved", summary="Better")
    record_use(temp_repo, "b-skill", target="pages/b.html", outcome="added", summary="New page")
    record_use(temp_repo, "a-skill", target="pages/a.html", outcome="degraded", summary="Regression")

    summary = summarize_impact(list_traces(temp_repo))
    assert summary["total"] == 3
    assert summary["by_outcome"]["improved"] == 1
    assert summary["by_outcome"]["added"] == 1
    assert summary["by_outcome"]["degraded"] == 1
    assert summary["by_target"]["pages/a.html"] == 2


def test_cli_impact(temp_repo: Path):
    create_skill(temp_repo, "impact-cli", "CLI impact command test skill.")
    assert (
        main(
            [
                "use",
                "impact-cli",
                "--target",
                "pages/pwa-test.html",
                "--outcome",
                "improved",
                "--summary",
                "PWA checklist applied",
                "--root",
                str(temp_repo),
            ]
        )
        == 0
    )
    assert main(["impact", "--root", str(temp_repo)]) == 0


def test_record_use_accepts_zero_context_values(temp_repo: Path):
    create_skill(temp_repo, "zero-ctx", "Zero context value trace test skill.")
    trace = record_use(
        temp_repo,
        "zero-ctx",
        target="pages/x.html",
        files_loaded=0,
        tokens_saved=0,
        query_budget=0,
        outcome="neutral",
        summary="Logged with zero counters",
    )
    assert trace["context"]["files_loaded"] == 0
    assert trace["context"]["tokens_saved_estimate"] == 0
    assert trace["context"]["query_budget"] == 0


def test_record_use_rejects_negative_counters(temp_repo: Path):
    create_skill(temp_repo, "neg-ctx", "Negative counter validation test skill.")
    import pytest

    with pytest.raises(ValueError, match="tokens_saved"):
        record_use(temp_repo, "neg-ctx", target="pages/x.html", tokens_saved=-1)


def test_next_trace_id_rejects_overflow(temp_repo: Path):
    from skilgraph.trace import next_trace_id, traces_dir

    directory = traces_dir(temp_repo)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "TRC-9999.json").write_text("{}", encoding="utf-8")
    import pytest

    with pytest.raises(ValueError, match="Trace ID limit"):
        next_trace_id(temp_repo)
