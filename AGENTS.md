# SkilGraph — agent instructions

**One-liner:** In a SkilGraph repo: **query → create skill if new workflow → execute → use → graph build.** Never ship example work without registering the skill.

## Execution mode (default)

**Act first, explain after.** Run tools/commands when the task is clear. Reply with outcome + blockers only — no preamble, no recap, no plan unless asked. See `.cursor/rules/action-first.mdc`.

## Mandatory checklist (every SkilGraph repo task)

Run in order. Do not treat this repo like a normal codebase and skip the skill system.

| Step | Command / action | When |
|------|------------------|------|
| 1 | `skilgraph query "<task>" --budget 1500` | **Before** reading skills or building anything |
| 2 | `skilgraph create <name> --description "..."` | Starting a **repeatable** workflow (e.g. website academy) |
| 3 | Execute using **skill references** | Not generic knowledge alone |
| 4 | `skilgraph use <skill> --target <path> --outcome improved --summary "..."` | After changing project files |
| 5 | `skilgraph graph build` | Before showing or exporting the graph |
| 6 | `skilgraph log <skill> --type gap --summary "..."` | When any step above was skipped |

**Rule:** Files under `examples/` (or any project folder) **≠ skills**. Only `instance/skills/` + registry entries appear in the graph. Building in `examples/` without `skilgraph create` leaves the graph empty.

**This monorepo** keeps skills under `instance/`; the CLI discovers it automatically from the repo root.

## Fast path (always do this first)

When the user asks about skills, workflows, or which file to read:

```bash
skilgraph query "<question>" --budget 1500
```

Load **only** the `source` files from the query result. Do not read all of `instance/skills/`.

If no graph exists: `skilgraph graph build` then query.

## Your responsibilities

1. **Query before loading** — use the skill graph for discovery
2. **Create skills from requests** — when a workflow will repeat (before building)
3. **Log improvement issues** — after skill use or when the checklist was skipped:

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
