# SkilGraph Architecture

SkilGraph is a portable framework for **creating**, **versioning**, **distributing**, and **self-improving** agent skills across Cursor, Claude Code, Codex, and OpenCode.

## Design goals

1. **Single source of truth** — `skills/` is canonical; wrappers get symlinks
2. **Focused units** — one skill, one workflow, clear triggers
3. **Observable use** — structured issue logging per invocation
4. **Closed-loop improvement** — issues → review → revision → version bump
5. **Token efficiency** — progressive disclosure via registry, graph query, and references

## System diagram

```mermaid
flowchart TB
    subgraph canonical [Canonical layer]
        SK[skills/name/SKILL.md]
        REF[references/]
        MAN[.skilgraph/manifest.json]
        ISS[.skilgraph/issues/]
    end

    subgraph lifecycle [Lifecycle CLI]
        CREATE[skilgraph create]
        LOG[skilgraph log]
        REV[skilgraph review]
        IMP[skilgraph improve]
        SYNC[skilgraph sync]
    end

    subgraph registry [Registry]
        IDX[registry/index.json]
    end

    subgraph adapters [Wrapper adapters]
        CUR[.cursor/skills/]
        CLA[.claude/skills/]
        COD[.codex/skills/]
        OPC[.opencode/skills/]
        AGT[.agents/skills/]
    end

    CREATE --> SK
    LOG --> ISS
    REV --> ISS
    IMP --> SK
    IMP --> MAN
    SYNC --> CUR & CLA & COD & OPC & AGT
    SK --> IDX
    MAN --> IDX
    ISS --> IDX
    SK -.-> REF
```

## Components

### 1. Skill registry (`registry/index.json`)

Central index for discovery. Each entry tracks:

- `name`, `version`, `description`
- `path` to canonical skill
- `status` (draft | active | deprecated)
- `open_issues` count
- `last_improved_at`

Refreshed via `sync_registry_from_disk()` when listing or logging issues.

### 2. Per-skill manifest (`skills/<name>/.skilgraph/manifest.json`)

Version history and metrics:

```json
{
  "name": "deploy-staging",
  "version": "0.1.0",
  "changelog": [{ "version": "0.1.0", "summary": "...", "issue_ids": [] }],
  "references": [{ "path": "references/deploy.md", "load_when": "..." }],
  "metrics": { "invocations": 0, "issues_logged": 0, "revisions": 0 }
}
```

### 3. Improvement issues store

One JSON file per issue: `skills/<name>/.skilgraph/issues/ISS-0001.json`

Issue types:

| Type | Purpose |
|------|---------|
| `gap` | Missing step, reference, or edge case |
| `correction` | Wrong or outdated instruction |
| `friction` | Works but confusing or token-heavy |
| `suggestion` | Optional enhancement |
| `praise` | Positive signal to preserve |

Each issue records `skill_version` at time of logging, wrapper context, and optional expected/actual fields for corrections.

### 4. Review / improve workflow

**Review** (`skilgraph review <skill>`):

- Counts open issues by type and wrapper
- Compares actionable count to `improvement.review_threshold` (default 3)
- Outputs recommendation: revise or wait

**Improve** (`skilgraph improve <skill>`):

- Maps each actionable issue to a planned change (add reference, fix instruction, simplify workflow)
- Outputs agent-executable plan
- With `--apply`: bumps patch version, appends changelog, updates registry

**Resolve** (`skilgraph resolve`):

- Marks individual issues resolved with action taken
- Keeps audit trail for what changed in which revision

### 5. Wrapper adapters

Adapters symlink (or copy) `skills/<name>/` to wrapper-native paths:

| Adapter | Project path | Notes |
|---------|--------------|-------|
| cursor | `.cursor/skills/` | Supports `disable-model-invocation` |
| claude | `.claude/skills/` | Claude Code compatible |
| codex | `.codex/skills/` | Generates `agents/openai.yaml` if missing |
| opencode | `.opencode/skills/` | Native skill tool discovery |
| agents | `.agents/skills/` | Open Agent Skills standard |

OpenCode also auto-loads `.claude/skills/` and `.agents/skills/`, so syncing to those paths gives broad compatibility.

### 6. Skill graph

Built into `packages/skilgraph/src/skilgraph/graph/`.

```
.skilgraph/graph.json       # skill + reference + issue nodes and edges
.skilgraph/graph-manifest.json  # file fingerprints for incremental rebuild
```

| Command | Purpose |
|---------|---------|
| `graph build` | Index all skills, references, sections, issues |
| `query "<q>" --budget N` | BFS traversal with token cap |
| `path <source> <target>` | Shortest path between nodes |
| `explain <node>` | Node metadata + neighbors |

Auto-rebuild triggers: create skill, log issue, improve --apply, sync.

### 7. Token efficiency (progressive disclosure)

```
Stage 1: registry description   (~100 tokens, always in skill list)
Stage 2: graph query            (budget-capped routing)
Stage 3: SKILL.md body          (loaded on invocation)
Stage 4: references/*.md        (loaded on demand per step)
Stage 5: scripts/*              (executed, not read into context)
```

The skill graph indexes **skills, references, and issues only** — scoped to skill lifecycle management.

## Schemas

JSON Schema definitions in `schema/`:

- `registry.schema.json`
- `skill-manifest.schema.json`
- `issue.schema.json`

## Extension points

- **Custom adapters** — implement `BaseAdapter` in `packages/skilgraph/src/skilgraph/adapters/`
- **Review hooks** — adjust threshold and actionable types in `.skilgraph/config.yaml`
- **CI validation** — validate schemas, SKILL.md line counts, frontmatter regex
- **Remote registry** — future: publish skill packs, pull updates

## CLI commands (v0.3)

| Command | Purpose |
|---------|---------|
| `graph build` | Build skill knowledge graph |
| `query "<q>"` | Query graph with token budget |
| `path <a> <b>` | Shortest path between nodes |
| `explain <node>` | Explain node + neighbors |
| `list [-v]` | Registry with optional stats |
| `validate` | Frontmatter, manifest, registry checks |
| `doctor` | Full health report + graph status |
| `use <skill>` | Record invocation metrics |
| `create` / `log` / `review` / `improve` / `sync` | Skill lifecycle |

## Non-goals (v0.1)

- Automatic LLM-driven skill rewriting without human/agent review
- Cross-repo skill marketplace
- Runtime skill invocation telemetry (only explicit logging)
