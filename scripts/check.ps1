# Run full local quality gate (Windows)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot/..

pip install -e "packages/skilgraph[dev]" | Out-Null

Write-Host ">> Ruff check"
ruff check packages/skilgraph/src packages/skilgraph/tests

Write-Host ">> Ruff format"
ruff format --check packages/skilgraph/src packages/skilgraph/tests

Write-Host ">> Schema sync"
python scripts/check_schema_sync.py

Write-Host ">> Pytest"
Push-Location packages/skilgraph
pytest -v --cov=skilgraph --cov-report=term-missing
Pop-Location

Write-Host ">> Validate + doctor"
skilgraph validate
skilgraph doctor

Write-Host "All checks passed."
