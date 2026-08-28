# Impact tracing

Record **which skill** was applied to **which project area**, what **outcome** it had, and how much **context was saved**.

## Why

SkilGraph tracks skill versions and issues. Impact traces add a **project map**:

- `website-styles` → `pages/dashboard.html` → **improved**
- `build-pwa` → `pages/pwa-test.html` → **added**
- Session used **query** with 1500 budget, loaded 2 files, saved ~12K tokens

This compounds like issues do — future sessions can run `skilgraph impact` instead of re-discovering what worked.

## Log after applying a skill

```bash
skilgraph use website-styles \
  --target pages/dashboard.html \
  --reference references/professional-dashboard.md \
  --outcome improved \
  --summary "KPI hierarchy, tabular nums, monochrome+accent" \
  --method query \
  --budget 1500 \
  --files-loaded 2 \
  --tokens-saved 12000 \
  --wrapper cursor
```

### Outcomes

| Value | Meaning |
|-------|---------|
| `improved` | Target quality/performance got better |
| `degraded` | Target got worse (log + fix skill) |
| `added` | New artifact (page, module, doc) created |
| `neutral` | Skill used, no clear quality change |

### Context fields

| Flag | Purpose |
|------|---------|
| `--method query\|path\|direct` | How the agent found the skill |
| `--budget` | Query token budget used |
| `--files-loaded` | Source files actually read |
| `--tokens-saved` | Estimate vs loading all skills / full tree |

## View impact

```bash
skilgraph impact
skilgraph impact --skill website-styles
skilgraph impact --target pages/dashboard.html
skilgraph impact --json
```

`skilgraph doctor` includes a summary when traces exist.

## Storage

Traces live in `.skilgraph/traces/TRC-*.json` (commit these — they are project memory, not ephemeral cache).

## Agent workflow

1. `skilgraph query` → load minimal sources
2. Apply skill to project code
3. `skilgraph use` with `--target`, `--outcome`, context fields
4. If something went wrong: `skilgraph log` (issue) **and** `skilgraph use ... --outcome degraded`
