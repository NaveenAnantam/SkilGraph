# Agent execution mode

SkilGraph repos should bias agents toward **action over narration**.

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
