# Agent execution mode

SkilGraph repos should bias agents toward **action over narration** and **skills over ad-hoc builds**.

## Mandatory task checklist

Do not skip — agents often treat SkilGraph repos as normal codebases and build under `examples/` without registering skills (graph stays empty).

| Step | Action |
|------|--------|
| 1 | `skilgraph query "<task>" --budget 1500` before reading skills or building |
| 2 | `skilgraph create <name>` when starting a repeatable workflow |
| 3 | Build using skill `references/` — not generic knowledge only |
| 4 | `skilgraph use` after changing project files |
| 5 | `skilgraph graph build` before showing or exporting the graph |
| 6 | `skilgraph log` when any step was skipped |

**Rule:** `examples/` ≠ skills. Only `instance/skills/` + registry entries appear in the graph.

## Repo hooks (already wired)

| Hook | Role |
|------|------|
| `AGENTS.md` | Fast path + execution defaults for all agents |
| `.cursor/rules/action-first.mdc` | Cursor: always-on concise execution rule |
| Skill graph query | Load minimal context before reading skills |

## Agent behavior

**Prefer**

```text
User: fix the doctor test
Agent: [runs pytest, edits file, re-runs] → "Fixed stale-graph assertion; 33/33 pass."
```

**Avoid**

```text
User: fix the doctor test
Agent: "I'll start by examining the test file and understanding the failure…"
       [long plan] [recap] [partial progress narrative]
```

## Token efficiency (same philosophy)

- `skilgraph query "<q>" --budget 1500` — cap discovery tokens
- Load `references/` only when a step requires detail
- New chat per milestone — conversation history dominates context (often 80%+)

## Cursor-specific levers (outside repo files)

- **User rules**: add "act first, minimal prose" globally in Cursor settings
- **Disable unused MCPs/skills**: shrinks tool + skills context every turn
- **`disable-model-invocation: true`** on optional skills — agent loads them only when relevant

## Logging friction

When an agent talks too much or asks unnecessarily:

```bash
skilgraph log skilgraph --type friction --summary "Verbose preamble before acting" --wrapper cursor
```

Then `skilgraph improve skilgraph --apply` after editing this reference or AGENTS.md.
