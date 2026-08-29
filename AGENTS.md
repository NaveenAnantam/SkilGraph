# SkilGraph — agent instructions

## Execution mode (default)

**Act first, explain after.** Run tools/commands when the task is clear. Reply with outcome + blockers only — no preamble, no recap, no plan unless asked. See `.cursor/rules/action-first.mdc`.

## Fast path (always do this first)

When the user asks about skills, workflows, or which file to read:

```bash
skilgraph query "<question>" --budget 1500
```

Load **only** the `source` files from the query result. Do not read all of `skills/`.

If no graph exists: `skilgraph graph build` then query.

**This monorepo** keeps skills under `instance/`; the CLI discovers it automatically from the repo root.

## Your responsibilities

1. **Query before loading** — use the skill graph for discovery
2. **Create skills from requests** — when a workflow will repeat
3. **Log improvement issues** — after skill use:

   ```bash
   skilgraph log <skill> --type gap|correction|friction --summary "..." --wrapper cursor
   ```

4. **Run improve when asked** — edit files per plan, then `improve --apply`
5. **Track impact** — after applying a skill to project code:

   ```bash
   skilgraph use <skill> --target pages/foo.html --reference references/bar.md \
     --outcome improved --summary "..." --method query --budget 1500 --tokens-saved 8000
   skilgraph impact
   ```

6. **Keep skills focused** — one skill = one workflow; detail in `references/`

## Skill graph commands

```bash
skilgraph graph build
skilgraph query "how to sync skills"
skilgraph path skilgraph "improvement loop"
skilgraph explain skilgraph
```

## Lifecycle commands

```bash
pip install -e "packages/skilgraph[dev]"
skilgraph list -v
skilgraph validate
skilgraph doctor
skilgraph create <name> --description "..."
skilgraph improve <skill> --apply
skilgraph sync --target all
```

## Progressive disclosure

| Layer | When |
|-------|------|
| Registry | Always (discovery) |
| Graph query | Before loading skills |
| SKILL.md | Skill invoked |
| references/ | Step requires detail |
