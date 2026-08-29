# SkilGraph instance (dogfood)

This directory is the **live SkilGraph instance** for this repository — skills, registry, schemas, and runtime state. The Python package and CI tooling live at the repo root (`packages/`, `.github/`, `docs/`).

## Layout

```
instance/
├── .skilgraph/       # config, graph output, impact traces
├── registry/         # skill index
├── schema/           # JSON schemas (synced with package)
└── skills/           # canonical skill tree
```

## Commands

From the **repo root**, the CLI auto-discovers this folder:

```bash
skilgraph validate
skilgraph graph build
skilgraph sync --target all
```

Adapter sync targets (`.cursor/skills/`, etc.) are written to the **repo root** via `adapters.project_root: ..` in config — so Cursor still discovers skills when the workspace is the monorepo.

## New standalone project

Use `skilgraph init` in an empty directory instead of copying `instance/` — see [examples/minimal-repo](../examples/minimal-repo/README.md).
