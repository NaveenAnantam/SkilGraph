from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from skilgraph.issues import WRAPPERS
from skilgraph.metrics import record_invocation
from skilgraph.paths import load_manifest, utc_now
from skilgraph.registry import get_skill, sync_registry_from_disk

OUTCOMES = {"improved", "degraded", "neutral", "added"}
METHODS = {"query", "path", "direct", "none"}
MAX_TRACE_NUM = 9999
Outcome = Literal["improved", "degraded", "neutral", "added"]
Method = Literal["query", "path", "direct", "none"]


def traces_dir(root: Path) -> Path:
    return root / ".skilgraph" / "traces"


def _has_trace_fields(
    *,
    target: str | None,
    reference: str | None,
    outcome: Outcome | None,
    summary: str | None,
    method: Method | None,
    query_budget: int | None,
    files_loaded: int | None,
    tokens_saved: int | None,
) -> bool:
    return any(
        value is not None
        for value in (
            target,
            reference,
            outcome,
            summary,
            method,
            query_budget,
            files_loaded,
            tokens_saved,
        )
    )


def _validate_non_negative(name: str, value: int) -> None:
    if value < 0:
        raise ValueError(f"{name} must be >= 0, got {value}")


@contextmanager
def _trace_write_lock(root: Path) -> Iterator[None]:
    directory = traces_dir(root)
    directory.mkdir(parents=True, exist_ok=True)
    lock_path = directory / ".write.lock"
    acquired = False
    for _ in range(100):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            acquired = True
            break
        except FileExistsError:
            time.sleep(0.01)
    if not acquired:
        raise TimeoutError("Could not acquire trace write lock")

    try:
        yield
    finally:
        lock_path.unlink(missing_ok=True)


def next_trace_id(root: Path) -> str:
    directory = traces_dir(root)
    directory.mkdir(parents=True, exist_ok=True)
    max_num = 0
    for path in directory.glob("TRC-*.json"):
        try:
            num = int(path.stem.split("-", 1)[1])
        except (IndexError, ValueError):
            continue
        max_num = max(max_num, num)
    next_num = max_num + 1
    if next_num > MAX_TRACE_NUM:
        raise ValueError(f"Trace ID limit reached (TRC-{MAX_TRACE_NUM:04d})")
    return f"TRC-{next_num:04d}"


def record_use(
    root: Path,
    skill: str,
    *,
    target: str | None = None,
    reference: str | None = None,
    outcome: Outcome | None = None,
    summary: str | None = None,
    method: Method | None = None,
    query_budget: int | None = None,
    files_loaded: int | None = None,
    tokens_saved: int | None = None,
    wrapper: str | None = None,
) -> dict[str, Any]:
    """Record skill use and optional project impact trace."""
    if not _has_trace_fields(
        target=target,
        reference=reference,
        outcome=outcome,
        summary=summary,
        method=method,
        query_budget=query_budget,
        files_loaded=files_loaded,
        tokens_saved=tokens_saved,
    ):
        record_invocation(root, skill)
        return {"skill": skill, "invocation_recorded": True}

    if outcome and outcome not in OUTCOMES:
        raise ValueError(f"Invalid outcome '{outcome}'. Choose from: {', '.join(sorted(OUTCOMES))}")
    if method and method not in METHODS:
        raise ValueError(f"Invalid method '{method}'. Choose from: {', '.join(sorted(METHODS))}")
    if query_budget is not None:
        _validate_non_negative("query_budget", query_budget)
    if files_loaded is not None:
        _validate_non_negative("files_loaded", files_loaded)
    if tokens_saved is not None:
        _validate_non_negative("tokens_saved", tokens_saved)

    entry = get_skill(root, skill)
    if entry is None:
        raise ValueError(f"Skill '{skill}' not found in registry")

    context: dict[str, Any] = {}
    if method:
        context["method"] = method
    if query_budget is not None:
        context["query_budget"] = query_budget
    if files_loaded is not None:
        context["files_loaded"] = files_loaded
    if tokens_saved is not None:
        context["tokens_saved_estimate"] = tokens_saved
    if wrapper:
        if wrapper not in WRAPPERS:
            raise ValueError(f"Invalid wrapper '{wrapper}'")
        context["wrapper"] = wrapper

    with _trace_write_lock(root):
        record_invocation(root, skill)
        manifest = load_manifest(root, skill)
        trace_id = next_trace_id(root)

        trace: dict[str, Any] = {
            "id": trace_id,
            "skill": skill,
            "skill_version": manifest["version"],
            "created_at": utc_now(),
        }
        if target:
            trace["target"] = target.replace("\\", "/")
        if reference:
            trace["reference"] = reference.replace("\\", "/")
        if outcome:
            trace["outcome"] = outcome
        if summary:
            trace["summary"] = summary
        if context:
            trace["context"] = context

        path = traces_dir(root) / f"{trace_id}.json"
        path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        manifest.setdefault("metrics", {})
        manifest["metrics"]["traces_logged"] = manifest["metrics"].get("traces_logged", 0) + 1
        from skilgraph.paths import save_manifest

        save_manifest(root, skill, manifest)

    sync_registry_from_disk(root)
    return trace


def list_traces(
    root: Path,
    *,
    skill: str | None = None,
    target: str | None = None,
    outcome: str | None = None,
) -> list[dict[str, Any]]:
    directory = traces_dir(root)
    if not directory.is_dir():
        return []

    traces: list[dict[str, Any]] = []
    for path in sorted(directory.glob("TRC-*.json")):
        try:
            trace = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if skill and trace.get("skill") != skill:
            continue
        if target:
            normalized = target.replace("\\", "/")
            trace_target = trace.get("target", "")
            if normalized not in trace_target and trace_target not in normalized:
                continue
        if outcome and trace.get("outcome") != outcome:
            continue
        traces.append(trace)
    return traces


def summarize_impact(traces: list[dict[str, Any]]) -> dict[str, Any]:
    by_outcome: dict[str, int] = {key: 0 for key in sorted(OUTCOMES)}
    by_skill: dict[str, int] = {}
    by_target: dict[str, int] = {}
    tokens_saved = 0
    files_loaded = 0
    methods: dict[str, int] = {}

    for trace in traces:
        outcome = trace.get("outcome", "neutral")
        if outcome in by_outcome:
            by_outcome[outcome] += 1
        skill = trace.get("skill", "?")
        by_skill[skill] = by_skill.get(skill, 0) + 1
        target = trace.get("target")
        if target:
            by_target[target] = by_target.get(target, 0) + 1
        ctx = trace.get("context", {})
        tokens_saved += int(ctx.get("tokens_saved_estimate", 0) or 0)
        files_loaded += int(ctx.get("files_loaded", 0) or 0)
        method = ctx.get("method")
        if method:
            methods[method] = methods.get(method, 0) + 1

    return {
        "total": len(traces),
        "by_outcome": by_outcome,
        "by_skill": dict(sorted(by_skill.items(), key=lambda item: (-item[1], item[0]))),
        "by_target": dict(sorted(by_target.items(), key=lambda item: (-item[1], item[0]))),
        "tokens_saved_estimate": tokens_saved,
        "files_loaded": files_loaded,
        "by_method": dict(sorted(methods.items(), key=lambda item: (-item[1], item[0]))),
    }


def format_impact_report(root: Path, traces: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    lines = [
        "# SkilGraph impact",
        "",
        f"Repo: {root}",
        f"Traces: {summary['total']}",
        "",
    ]

    if summary["total"]:
        lines.append("## Outcomes")
        for outcome, count in summary["by_outcome"].items():
            if count:
                lines.append(f"- {outcome}: {count}")
        lines.append("")

        if summary["tokens_saved_estimate"] or summary["files_loaded"]:
            lines.append("## Context efficiency")
            if summary["tokens_saved_estimate"]:
                lines.append(f"- Estimated tokens saved: ~{summary['tokens_saved_estimate']:,}")
            if summary["files_loaded"]:
                lines.append(f"- Files loaded (logged): {summary['files_loaded']}")
            if summary["by_method"]:
                lines.append(
                    "- Discovery methods: "
                    + ", ".join(f"{k} ({v})" for k, v in summary["by_method"].items())
                )
            lines.append("")

        if summary["by_target"]:
            lines.append("## By project target")
            for target, count in list(summary["by_target"].items())[:12]:
                lines.append(f"- {target}: {count} trace(s)")
            lines.append("")

        if summary["by_skill"]:
            lines.append("## By skill")
            for skill, count in summary["by_skill"].items():
                lines.append(f"- {skill}: {count} trace(s)")
            lines.append("")

        lines.append("## Recent traces")
        for trace in traces[-10:]:
            parts = [trace["id"], trace.get("skill", "?")]
            if trace.get("target"):
                parts.append(f"-> {trace['target']}")
            if trace.get("outcome"):
                parts.append(f"[{trace['outcome']}]")
            if trace.get("summary"):
                parts.append(trace["summary"][:80])
            lines.append("- " + " ".join(parts))
    else:
        lines.append("No impact traces yet.")
        lines.append("")
        lines.append("Log skill use on project areas with:")
        lines.append(
            '`skilgraph use <skill> --target pages/foo.html --outcome improved --summary "..."`'
        )

    return "\n".join(lines).rstrip()
