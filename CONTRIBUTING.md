# Contributing to SkilGraph

Thanks for your interest in SkilGraph.

## Development setup

```bash
git clone https://github.com/NaveenAnantam/SkilGraph.git
cd SkilGraph
pip install -e "packages/skilgraph[dev]"
pytest -v packages/skilgraph
```

## Pull request checklist

- [ ] Tests pass (`pytest -v packages/skilgraph`)
- [ ] Validation passes (`skilgraph validate`)
- [ ] New skills follow frontmatter conventions (kebab-case name, description with WHAT + WHEN)
- [ ] SKILL.md stays under 500 lines; detail goes in `references/`

## Skill authoring guidelines

1. One skill = one focused workflow
2. Description must work for discovery without reading the body
3. Log improvement issues after real use
4. Run `skilgraph sync --target all` after skill changes

## Contact

Naveen Anantam — [naveenanantam@outlook.com](mailto:naveenanantam@outlook.com)
