## Summary

<!-- What changed and why? One or two sentences. -->

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] Documentation
- [ ] Skill authoring (under `skills/`)
- [ ] CI / tooling
- [ ] Breaking change

## Test plan

<!-- Commands run and results. -->

- [ ] `ruff check packages/skilgraph/src packages/skilgraph/tests`
- [ ] `ruff format --check packages/skilgraph/src packages/skilgraph/tests`
- [ ] `pytest -v --cov=skilgraph` (in `packages/skilgraph`)
- [ ] `python scripts/check_schema_sync.py` (if schemas changed)
- [ ] `skilgraph validate`
- [ ] `skilgraph doctor`

## Checklist

- [ ] CHANGELOG updated for user-visible changes
- [ ] If `instance/schema/*.json` changed, bundled copies updated in `packages/skilgraph/src/skilgraph/schemas/`
- [ ] New skills use kebab-case names and WHAT + WHEN descriptions
- [ ] SKILL.md stays under 500 lines (detail in `references/`)

## Related issues

<!-- Link issues: Fixes #123 -->
