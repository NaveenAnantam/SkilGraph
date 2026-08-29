# Changelog

All notable changes to SkilGraph are documented here.

## [0.3.1] — 2026-08-29

### Added

- **Skill-to-skill graph edges** — `uses_skill` (explicit `[name](skill:name)` links in SKILL.md), `related_skill` (manifest `related_skills`), `related_keywords` (inferred overlap), `co_target` (shared impact trace targets)
- HTML export highlights skill-to-skill edges with thicker, brighter lines

### Changed

- **`sync_registry_from_disk`** — prunes registry entries when skill directories are removed
- **`skilgraph path`** — resolves spaced section labels (`improvement loop` matches `improvement-loop`)
- CLI stdout uses UTF-8 on Windows for `skilgraph impact` output
- Test suite — 49 tests
- Graph stale detection includes manifest `related_skills` and impact trace files

### Fixed

- Windows charmap crash on impact report (Unicode arrows replaced with ASCII)

## [0.3.0] — 2026-08-29

### Added

- **`skilgraph doctor [--fix]`** — repo troubleshooter for config, registry, skills, graph, adapters, and broken reference links; `--fix` syncs registry, rebuilds graph, and syncs adapters
- **`skilgraph use`** — extended to record skill-to-target impact traces (outcome, context method, token budget, files loaded, tokens saved)
- **`skilgraph impact`** — report of which skills were applied to which project areas and what changed
- **`skilgraph graph export html`** — self-contained interactive graph visualization (pan, zoom, type filters, node details)
- **Impact trace schema** — `schema/trace.schema.json`; traces stored in `.skilgraph/traces/`
- **Agent execution mode** — `.cursor/rules/action-first.mdc` and reference docs for concise, action-first agent behavior
- **Reference docs** — `impact-tracing.md`, `agent-execution.md`; updated `skill-graph.md`

### Changed

- **`skilgraph query`** — always returns routing hits at low cost; flags when full source load exceeds `--budget` instead of returning zero results
- **`skilgraph validate`** — validates registry structure (object root, list skills, string names); skips malformed issue JSON safely
- **Test suite** — 44 tests (doctor, traces, graph export, query budget regression)

### Fixed

- Doctor is read-only unless `--fix` (no silent registry mutation during diagnosis)
- HTML graph layout uses correct graph-space origin for pan/zoom
- Trace recording accepts zero-valued context counters; rejects negatives; file lock for concurrent writes; ID ceiling at `TRC-9999`

## [0.1.0] — 2026-08-28

### Added

- Initial release — skill registry, create/log/review/improve loop, skill graph (build/query/path/explain), wrapper adapters (Cursor, Claude, Codex, OpenCode, agents), validation, sync

[0.3.1]: https://github.com/NaveenAnantam/SkilGraph/compare/d53823b...HEAD
[0.3.0]: https://github.com/NaveenAnantam/SkilGraph/compare/15ff831...c00a312
[0.1.0]: https://github.com/NaveenAnantam/SkilGraph/releases/tag/v0.1.0
