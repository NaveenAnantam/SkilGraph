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
3. Read only the `source` paths in the result (query returns **pointers** even when a file exceeds budget)
4. If a hit says "over budget", load that source directly or raise `--budget`
5. Or use `skilgraph path <skill> "<topic>"` for label-based routing
6. Execute the workflow
7. Log gaps with `skilgraph log`

## Query vs path

| Command | Best for |
|---------|----------|
| `query` | Natural-language discovery across the whole graph |
| `path` | Known skill name → specific reference/section label |

Query always returns routing hits at low cost. `tokens_estimate` on a node is the **full file load** size — it no longer suppresses hits, but flags when `--budget` is too low to load the entire file in one pass.

## Auto-rebuild

The graph rebuilds automatically when skills change (create, log issue, improve, sync) if file fingerprints differ.
