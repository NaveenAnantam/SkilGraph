# Contributing to SkilGraph

Thanks for your interest in SkilGraph.

## Development setup

```bash
git clone https://github.com/NaveenAnantam/SkilGraph.git
cd SkilGraph
pip install -e "packages/skilgraph[dev]"
pre-commit install   # optional but recommended
```

## Quality gates (run before PR)

```bash
# From repo root
make check             # Linux/macOS
# or
pwsh scripts/check.ps1 # Windows

# Individual steps
ruff check packages/skilgraph/src packages/skilgraph/tests
ruff format --check packages/skilgraph/src packages/skilgraph/tests
pytest -v --cov=skilgraph packages/skilgraph
python scripts/check_schema_sync.py
skilgraph validate
skilgraph doctor
```

## Pull request checklist

- [ ] Tests pass with coverage gate (`pytest --cov=skilgraph` in `packages/skilgraph`)
- [ ] Ruff check and format pass
- [ ] If you changed `instance/schema/*.json`, copy to `packages/skilgraph/src/skilgraph/schemas/` (CI enforces sync)
- [ ] Validation passes (`skilgraph validate`)
- [ ] New skills follow frontmatter conventions (kebab-case name, description with WHAT + WHEN)
- [ ] SKILL.md stays under 500 lines; detail goes in `references/`
- [ ] CHANGELOG updated for user-visible changes

## Skill authoring guidelines

1. One skill = one focused workflow
2. Description must work for discovery without reading the body
3. Log improvement issues after real use
4. Run `skilgraph sync --target all` after skill changes

## Code of conduct

See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Security

See [SECURITY.md](SECURITY.md) for vulnerability reporting.

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md) for known gaps and priorities.

## Contact

Naveen Anantam — [naveenanantam@outlook.com](mailto:naveenanantam@outlook.com)
