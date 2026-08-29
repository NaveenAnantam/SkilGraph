# SkilGraph roadmap and honest gaps

This document captures known weaknesses, future risks, and the path to a production-grade tool. It is intentionally critical — use it as a checklist, not marketing.

## Current maturity: early beta

SkilGraph is useful as **local infrastructure** for skill authoring and agent routing. It is **not yet** a polished product you'd drop into a regulated or large engineering org without caveats.

| Area | Status | Risk if ignored |
|------|--------|-----------------|
| JSON Schema validation | Wired in v0.4 | Drift between hand-rolled checks and schemas |
| Lint / format / CI | Ruff + coverage gate | Style regressions, untested CLI paths |
| PyPI distribution | Not published | `pip install skilgraph` from Git only |
| CLI modularization | Single large `cli.py` | Hard to test, hard to extend |
| Type safety | Partial mypy | Runtime surprises in edge cases |
| Security model | File-based trust | Malicious skill content = prompt injection surface |
| Multi-user / teams | None | No RBAC, audit, or remote registry |
| Observability | Local traces only | No aggregation across projects |

## Architectural debt

1. **Monolithic CLI** — 40+ commands in one module. Split into `cli/` subcommands with shared context.
2. **Dual schema locations** — `schema/` at repo root and bundled `skilgraph/schemas/`. CI enforces sync; prefer code-gen or single source later.
3. **Adapter config drift** — Python defaults, `config.yaml`, and `adapters/*/adapter.json` can disagree. Doctor should diff all three.
4. **HTML export** — Large inline template in Python. Extract to template file + snapshot test.
5. **Graph rebuild** — Full rebuild on many mutations. Incremental updates would scale better for 100+ skills.
6. **Query ranking** — Keyword/heuristic based, not embeddings. Fine for <50 skills; weak at semantic discovery at scale.

## Professionalization checklist

### Done (v0.4)

- [x] `jsonschema` validation in `skilgraph validate`
- [x] Bundled schemas + `init` copies them
- [x] Ruff, pre-commit, coverage in CI
- [x] `SECURITY.md`, `CODE_OF_CONDUCT.md`, Dependabot
- [x] Hardened JSON loaders (registry, graph, issues)
- [x] `py.typed` marker for PEP 561
- [x] Open Agent Skills adapter metadata

### Next (v0.5)

- [ ] Publish to PyPI + release workflow
- [ ] Split `cli.py` into subcommand modules
- [ ] CLI integration tests for `init`, `log`, `use`, `issues`, `resolve`
- [ ] Doctor: adapter config parity checks
- [ ] `skilgraph check` alias = validate + doctor (non-fix)
- [ ] Document threat model for untrusted skills

### Later (v1.0)

- [ ] Optional semantic query (embeddings plugin)
- [ ] Skill signing / provenance metadata
- [ ] Remote registry sync (team hub)
- [ ] VS Code / Cursor extension (graph UI, query from palette)
- [ ] Performance benchmarks published in CI

## Using SkilGraph in a professional team

**Do:**

- Pin `skilgraph` version in project dev dependencies
- Run `skilgraph validate` and `skilgraph doctor` in CI
- Treat `skills/` like code: PR review, semver, changelog
- Keep SKILL.md under 500 lines; references for detail
- Log issues after real agent sessions; improve on cadence

**Don't:**

- Trust skills from untrusted third parties without review
- Rely on graph query alone for safety-critical workflows
- Skip `sync` after skill changes — wrappers will drift
- Store secrets in skill files or issue logs

## Feedback

Open an issue or email [naveenanantam@outlook.com](mailto:naveenanantam@outlook.com) with production blockers you hit — this roadmap prioritizes real friction.
