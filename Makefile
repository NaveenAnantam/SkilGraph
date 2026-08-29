.PHONY: check install test lint format validate doctor

install:
	pip install -e "packages/skilgraph[dev]"

lint:
	ruff check packages/skilgraph/src packages/skilgraph/tests
	ruff format --check packages/skilgraph/src packages/skilgraph/tests
	python scripts/check_schema_sync.py

format:
	ruff format packages/skilgraph/src packages/skilgraph/tests
	ruff check --fix packages/skilgraph/src packages/skilgraph/tests

test:
	cd packages/skilgraph && pytest -v --cov=skilgraph --cov-report=term-missing

validate:
	skilgraph validate

doctor:
	skilgraph doctor

check: lint test validate doctor
