# Skill graph

SkilGraph includes a built-in **skill graph** for token-efficient discovery.

## What the graph indexes

- **Skills** — `SKILL.md` frontmatter, description, tags
- **References** — files linked from SKILL.md (`references/*.md`)
- **Sections** — headings within SKILL.md
- **Issues** — improvement issues linked to skills
- **Edges** — `has_reference`, `has_section`, `affects`, plus **skill-to-skill** links below

### Skill-to-skill links (interconnect related skills)

Skills appear as isolated stars until you connect them. SkilGraph infers or extracts these edge types:

| Edge | How it is created |
|------|-------------------|
| `uses_skill` | Explicit link in SKILL.md: `[website-styles](skill:website-styles)` |
| `related_skill` | Declared in `.skilgraph/manifest.json`: `"related_skills": ["build-pwa"]` |
| `shared_tags` | Overlapping tags in registry |
| `related_keywords` | 2+ shared keywords across descriptions (name, tags, body) |
| `co_target` | Both skills logged via `skilgraph use` on the same project file |

**Example — link your Style Lab skills:**

```markdown
<!-- skills/build-pwa/SKILL.md -->
Works with [website-styles](skill:website-styles) for page layout and [modern-web-ui](skill:modern-web-ui) for polish.
```

In `skills/website-styles/.skilgraph/manifest.json`:

```json
{
  "related_skills": ["build-pwa", "modern-web-ui"]
}
```

Then `skilgraph graph build` and re-export HTML — skills connect in the visualization and `skilgraph path build-pwa website-styles` finds cross-skill routes.

## What this replaces (vs external graph tools)

SkilGraph's graph is **native and skill-aware** — not a generic repo indexer:

- Token-budget **query** before loading skills
- Nodes typed as skill / reference / section / issue
- Tied to **improvement loop** (issues become graph nodes)
- **Impact traces** can infer `co_target` links from real project use

Output: `.skilgraph/graph.json` + optional `.skilgraph/graph.html`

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
