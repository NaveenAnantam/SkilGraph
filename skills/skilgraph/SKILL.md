---
name: skilgraph
description: Create, version, log, and improve agent skills in a SkilGraph repo. Use when authoring skills from user requests, querying the skill graph, logging gaps after skill use, or syncing skills to Cursor, Claude Code, Codex, or OpenCode.
metadata:
  skilgraph-version: "0.2.0"
---

# SkilGraph

SkilGraph treats skills as **focused, versioned workflow units** with a built-in **skill graph** for token-efficient discovery.

## Fast path — query before loading

If `.skilgraph/graph.json` exists and the user asks about skills, workflows, or which file to read:

```bash
skilgraph query "<question>" --budget 1500
```

Load **only** the source files returned by the query. Do not read all of `skills/` or every `SKILL.md`.

If no graph exists: `skilgraph graph build` then query.

## Core loop

```
Request → query graph → load minimal context → use skill → log issue → review → improve → rebuild graph
```

## When to use

- User wants a **new skill** from a request
- Need to find **which skill or reference** applies (query first)
- A skill was used and something was **missing, wrong, or slow**
- Skills need syncing to **Cursor, Claude Code, Codex, or OpenCode**
- Agent is **too verbose** — see [references/agent-execution.md](references/agent-execution.md)

## Quick commands

```bash
skilgraph graph build
skilgraph query "how do I log a skill gap"
skilgraph path skilgraph "improvement loop"
skilgraph explain skilgraph
skilgraph list -v
skilgraph validate
skilgraph create my-skill --description "..."
skilgraph log my-skill --type gap --summary "..."
skilgraph improve my-skill --apply
skilgraph sync --target all
```

## Progressive disclosure (3 layers)

| Layer | Loaded when | Example |
|-------|-------------|---------|
| Registry description | Always (skill list) | `registry/index.json` |
| SKILL.md body | Skill invoked | Routing + constraints |
| references/*.md | Query/step requires it | Detailed procedures |

See [references/skill-graph.md](references/skill-graph.md) for graph details.

## Create a skill from a request

Read [references/create-from-request.md](references/create-from-request.md).

See [references/impact-tracing.md](references/impact-tracing.md) for skill-to-target impact logs.

## Log and improve

Read [references/improvement-loop.md](references/improvement-loop.md).

## Log improvements

```bash
skilgraph log <skill> --type gap|correction|friction --summary "..." --wrapper cursor
```
