#!/usr/bin/env python3
"""Ensure repo-root schema/ matches bundled package schemas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_SCHEMA = ROOT / "schema"
PKG_SCHEMA = ROOT / "packages" / "skilgraph" / "src" / "skilgraph" / "schemas"


def main() -> int:
    if not REPO_SCHEMA.is_dir() or not PKG_SCHEMA.is_dir():
        print("Schema directories missing.", file=sys.stderr)
        return 1

    repo_files = sorted(REPO_SCHEMA.glob("*.json"))
    pkg_files = sorted(PKG_SCHEMA.glob("*.json"))
    repo_names = {p.name for p in repo_files}
    pkg_names = {p.name for p in pkg_files}

    if repo_names != pkg_names:
        print(f"Schema file sets differ:\n  repo: {sorted(repo_names)}\n  pkg:  {sorted(pkg_names)}", file=sys.stderr)
        return 1

    mismatches: list[str] = []
    for name in sorted(repo_names):
        repo_text = (REPO_SCHEMA / name).read_text(encoding="utf-8")
        pkg_text = (PKG_SCHEMA / name).read_text(encoding="utf-8")
        if repo_text != pkg_text:
            mismatches.append(name)

    if mismatches:
        print("Bundled schemas out of sync with repo schema/:", ", ".join(mismatches), file=sys.stderr)
        print("Copy schema/*.json to packages/skilgraph/src/skilgraph/schemas/", file=sys.stderr)
        return 1

    print(f"OK: {len(repo_names)} schema(s) in sync.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
