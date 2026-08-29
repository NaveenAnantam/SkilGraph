<p align="center">
  <img src="assets/skilgraph-banner.png" alt="SkilGraph — versioned, self-improving agent skills" width="900"/>
</p>

<p align="center">
  <strong>Versioned, self-improving agent skills for Cursor, Claude Code, Codex, and OpenCode.</strong>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#features">Features</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#whats-new">What's new</a> ·
  <a href="#install">Install</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/ROADMAP.md">Roadmap</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="#license">License</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10+-blue.svg" alt="Python 3.10+"/>
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="MIT License"/>
  <img src="https://img.shields.io/badge/skills-self--improving-teal.svg" alt="Self-improving skills"/>
</p>

---

SkilGraph keeps agent skills as **focused, versioned workflow units**. Log gaps when a skill is used, turn feedback into revisions, and sync the same skills to every coding wrapper you use — with a built-in **skill graph** so agents load only what they need.

## Why SkilGraph?

| Problem | SkilGraph solution |
|---------|-------------------|
| Skills bloat context windows | Skill graph query with token budget |
| Each wrapper has its own skill path | One canonical `skills/` tree + adapter sync |
| Improvements stay in chat history | Structured issue log + review/improve loop |
| No version history for skills | Per-skill manifest, changelog, semver bumps |
| Can't tell which skill helped which file | Impact traces: skill → target → outcome |
| Repo health issues go unnoticed | `doctor` troubleshooter with optional `--fix` |

## What's new

- **Skill interlinks** — connect related skills via `[other](skill:other)` in SKILL.md, `related_skills` in manifest, keyword overlap, shared tags, or impact `co_target` edges
- **Doctor** — `skilgraph doctor [--fix]` checks config, registry, graph, adapters, and broken references; `--fix` applies safe repairs
- **Impact tracing** — `skilgraph use` + `skilgraph impact` log which skill touched which project file and whether it improved, degraded, or added something
- **Graph HTML export** — `skilgraph graph export html` — interactive map with thicker lines for skill-to-skill links
- **Smarter query** — `skilgraph query` always returns routing hits; flags when a source file exceeds your token budget
- **Schema validation** — JSON Schema checks on registry, manifests, and issues (v0.4)
- **Professional CI** — Ruff, coverage gate, pre-commit, Dependabot
- **56 tests** — doctor, traces, graph export, interlinks, schema validation

See [CHANGELOG.md](CHANGELOG.md) for full release notes.

## Features

- **Skill registry** — discover skills by name, description, version, and status
- **Create from requests** — scaffold a new skill in one command
- **Improvement issues** — log gaps, corrections, and friction after every use
- **Review & improve** — aggregate issues into a revision plan; bump version on apply
- **Skill graph** — `build`, `query`, `path`, `explain` for token-efficient discovery
- **Skill interlinks** — cross-skill edges (`uses_skill`, `related_skill`, `related_keywords`, `co_target`) so agents see which skills work together
- **Graph HTML export** — interactive pan/zoom visualization of skills, references, sections, and issues
- **Impact tracing** — record skill → project target → outcome; report context savings
- **Wrapper adapters** — sync to Cursor, Claude Code, Codex, OpenCode, and Open Agent Skills
- **Validation & doctor** — frontmatter checks, registry validation, adapter sync status, `--fix` auto-repair

## Screenshots

### Interactive skill graph

Export a pan/zoom map of skills, references, sections, and cross-skill links:

```bash
skilgraph graph build
skilgraph graph export html
```

<p align="center">
  <img src="docs/screenshots/skill-graph.png" alt="SkilGraph interactive skill graph — skills, references, and sections" width="900"/>
</p>

### Token-budget query

Agents query the graph before loading skills — only relevant files within your token budget:

<p align="center">
  <img src="docs/screenshots/cli-query.png" alt="skilgraph query with token budget" width="780"/>
</p>

### Repo health check

One command validates config, registry, graph, adapters, and references:

<p align="center">
  <img src="docs/screenshots/cli-doctor.png" alt="skilgraph doctor health report" width="780"/>
</p>

### Impact tracing

Track which skill changed which project file and estimate context savings:

<p align="center">
  <img src="docs/screenshots/cli-impact.png" alt="skilgraph use and impact trace report" width="780"/>
</p>

## Quick start

```bash
git clone https://github.com/NaveenAnantam/SkilGraph.git
cd SkilGraph
pip install -e "packages/skilgraph[dev]"

skilgraph graph build
skilgraph graph export html
skilgraph list -v
skilgraph doctor
```

### Create a skill

```bash
skilgraph create deploy-staging \
  --description "Deploy the app to staging with pre-flight checks. Use when the user asks to deploy to staging."

# Edit skills/deploy-staging/SKILL.md and references/
skilgraph sync --target all
```

### Self-improve loop

```bash
# After using a skill, log what went wrong
skilgraph log deploy-staging --type gap --summary "Missing rollback step" --wrapper cursor

# When enough issues accumulate
skilgraph review deploy-staging
skilgraph improve deploy-staging          # draft plan
# ... edit SKILL.md / references/ ...
skilgraph improve deploy-staging --apply    # bump version, resolve issues
skilgraph sync --target all
```

### Track skill impact on your project

```bash
# After applying a skill to a file
skilgraph use website-styles \
  --target pages/dashboard.html \
  --reference references/professional-dashboard.md \
  --outcome improved \
  --summary "KPI hierarchy and tabular nums applied" \
  --method query --budget 1500 --files-loaded 2 --tokens-saved 12000

skilgraph impact
```

### Query before loading (save tokens)

```bash
skilgraph query "how do I log a skill gap" --budget 1500
skilgraph path skilgraph "improvement loop"
skilgraph explain skilgraph
```

## Install

**Requirements:** Python 3.10+

```bash
pip install -e packages/skilgraph
```

With test dependencies:

```bash
pip install -e "packages/skilgraph[dev]"
pytest -v packages/skilgraph
```

## Use in any project

1. Copy or submodule this repo into your project
2. Add project-specific skills under `skills/`
3. Run `skilgraph sync --target all`

| Wrapper | Sync target |
|---------|-------------|
| Cursor | `.cursor/skills/` |
| Claude Code | `.claude/skills/` |
| Codex | `.codex/skills/` |
| OpenCode | `.opencode/skills/` |
| Open Agent Skills | `.agents/skills/` |

## CLI reference

| Command | Description |
|---------|-------------|
| `skilgraph init [path]` | Bootstrap a new SkilGraph repo |
| `skilgraph create <name> --description "..."` | Scaffold a skill |
| `skilgraph list [-v]` | List registered skills |
| `skilgraph log <skill> --type gap --summary "..."` | Log an improvement issue |
| `skilgraph issues <skill> [--status open]` | List improvement issues |
| `skilgraph resolve <skill> <issue-id> --action ...` | Resolve an issue |
| `skilgraph use <skill> [--target PATH] [--outcome improved\|degraded\|added]` | Record skill use + project impact |
| `skilgraph impact [--skill NAME] [--target PATH]` | Skill-to-target trace report |
| `skilgraph review <skill>` | Review open issues |
| `skilgraph improve <skill> [--apply]` | Plan or apply a revision |
| `skilgraph graph build` | Build the skill graph |
| `skilgraph graph export html [--output PATH]` | Export interactive HTML visualization |
| `skilgraph query "<question>" [--budget N]` | Query graph with token cap |
| `skilgraph path <source> <target>` | Shortest path between nodes |
| `skilgraph explain <node>` | Explain a graph node |
| `skilgraph sync --target all` | Sync skills to wrapper paths |
| `skilgraph validate` | Validate skills and registry |
| `skilgraph doctor [--fix]` | Full repo health check and troubleshooter |

## Repository layout

```
SkilGraph/
├── packages/skilgraph/     # Python CLI (the product)
├── instance/               # Live skill instance (registry, skills, schemas)
│   ├── skills/             # Canonical skills
│   ├── registry/
│   └── .skilgraph/
├── docs/                   # Architecture, roadmap, adapter metadata, screenshots
├── examples/minimal-repo/  # Bootstrap guide for new projects
├── scripts/                # Local check scripts
├── .github/                # CI, issue/PR templates
└── AGENTS.md               # Instructions for coding agents
```

The CLI auto-discovers `instance/` when run from the repo root. Standalone projects use the same layout at their root after `skilgraph init`.

## Progressive disclosure

SkilGraph loads context in layers to keep token use low:

1. **Registry** — name + description only (~100 tokens per skill)
2. **Graph query** — budget-capped routing; always returns file pointers even when a source exceeds budget
3. **SKILL.md** — workflow and constraints when a skill is invoked
4. **references/** — detailed procedures loaded on demand
5. **Impact traces** — optional log of which skill changed which project file

## Contributing

Contributions welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, quality gates, and the PR checklist. For known gaps and production guidance, see [docs/ROADMAP.md](docs/ROADMAP.md).

## Author

**Naveen Anantam**  
[naveenanantam@outlook.com](mailto:naveenanantam@outlook.com)

## License

MIT — see [LICENSE](LICENSE).
