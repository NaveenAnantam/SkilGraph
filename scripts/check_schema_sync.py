#!/usr/bin/env python3
"""Ensure instance schema/ matches bundled package schemas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTANCE_SCHEMA = ROOT / "instance" / "schema"
PKG_SCHEMA = ROOT / "packages" / "skilgraph" / "src" / "skilgraph" / "schemas"


def main() -> int:
    if not INSTANCE_SCHEMA.is_dir() or not PKG_SCHEMA.is_dir():
        print("Schema directories missing.", file=sys.stderr)
        return 1

    instance_files = sorted(INSTANCE_SCHEMA.glob("*.json"))
    pkg_files = sorted(PKG_SCHEMA.glob("*.json"))
    instance_names = {p.name for p in instance_files}
    pkg_names = {p.name for p in pkg_files}

    if instance_names != pkg_names:
        print(
            f"Schema file sets differ:\n  instance: {sorted(instance_names)}\n  pkg:  {sorted(pkg_names)}",
            file=sys.stderr,
        )
        return 1

    mismatches: list[str] = []
    for name in sorted(instance_names):
        instance_text = (INSTANCE_SCHEMA / name).read_text(encoding="utf-8")
        pkg_text = (PKG_SCHEMA / name).read_text(encoding="utf-8")
        if instance_text != pkg_text:
            mismatches.append(name)

    if mismatches:
        print("Bundled schemas out of sync with instance/schema/:", ", ".join(mismatches), file=sys.stderr)
        print(
            "Copy instance/schema/*.json to packages/skilgraph/src/skilgraph/schemas/",
            file=sys.stderr,
        )
        return 1

    print(f"OK: {len(instance_names)} schema(s) in sync.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
