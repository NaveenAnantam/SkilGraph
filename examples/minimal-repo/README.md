# Minimal SkilGraph repo

This example shows the smallest layout SkilGraph expects after `skilgraph init`.

## Bootstrap

```bash
mkdir my-skills && cd my-skills
skilgraph init .
skilgraph create hello-world --description "Say hello with project conventions. Use when greeting users."
skilgraph validate
skilgraph graph build
```

## Resulting tree

```
my-skills/
├── .skilgraph/
│   ├── config.yaml
│   └── traces/
├── registry/
│   └── index.json
├── schema/                 # copied from bundled schemas on init
│   ├── registry.schema.json
│   ├── skill-manifest.schema.json
│   ├── issue.schema.json
│   └── trace.schema.json
└── skills/
    └── hello-world/
        ├── SKILL.md
        ├── references/
        └── .skilgraph/
            └── manifest.json
```

## Next steps

1. Edit `skills/hello-world/SKILL.md` and add `references/` as needed
2. `skilgraph sync --target cursor` (or `all`) to link into your wrapper
3. After agent use: `skilgraph log hello-world --type gap --summary "..."`
4. In CI: `pip install skilgraph && skilgraph validate && skilgraph doctor`

See the [main README](../README.md) and [ROADMAP](../docs/ROADMAP.md) for production guidance.
