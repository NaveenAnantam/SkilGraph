# Create a skill from a user request

## Goal

Produce a **focused** skill — one workflow, one outcome — not a general-purpose assistant.

## Steps

1. **Extract intent**
   - What task repeats?
   - What triggers it (keywords, file types, commands)?
   - What must never happen (scope boundaries)?

2. **Name the skill**
   - kebab-case, max 64 chars
   - Specific: `deploy-staging` not `deployment-helper`

3. **Write the description** (discovery metadata)
   - Third person
   - WHAT + WHEN + trigger keywords
   - Example: "Generates release notes from merged PRs. Use when preparing a tagged GitHub release."

4. **Scaffold**

   ```bash
   skilgraph create <name> --description "<description>"
   ```

5. **Author SKILL.md**
   - Frontmatter: `name`, `description`
   - Sections: When to use, Workflow, Log improvements, References
   - Move long procedures to `references/`

6. **Sync to wrappers**

   ```bash
   skilgraph sync --target all
   ```

## Quality bar

- [ ] Description would route correctly without reading the body
- [ ] Workflow is actionable in ≤10 steps
- [ ] No duplicated content between SKILL.md and references
- [ ] Boundaries explicit ("Use ONLY when...")

## Anti-patterns

- One skill that does unrelated tasks
- Pasting entire API docs into SKILL.md
- Generic advice the model already knows
