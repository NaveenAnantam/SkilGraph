# Skill graph

SkilGraph includes a built-in **skill graph** for token-efficient discovery.

## What the graph indexes

- **Skills** — `SKILL.md` frontmatter, description, tags
- **References** — files linked from SKILL.md (`references/*.md`)
- **Sections** — headings within SKILL.md
- **Issues** — improvement issues linked to skills
- **Edges** — `has_reference`, `has_section`, `affects`, `shared_tags`

Output: `.skilgraph/graph.json`

## Commands

```bash
skilgraph graph build
skilgraph query "how to sync skills" --budget 1500
skilgraph path skilgraph "improvement loop"
skilgraph explain skilgraph
```

## Agent workflow

1. User asks a question about skills or workflows
2. Run `skilgraph query "<question>" --budget 1500`
3. Read only the `source` paths in the result
4. Execute the workflow
5. Log gaps with `skilgraph log`

## Auto-rebuild

The graph rebuilds automatically when skills change (create, log issue, improve, sync) if file fingerprints differ.
