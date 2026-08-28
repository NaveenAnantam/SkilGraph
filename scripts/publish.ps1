#!/usr/bin/env pwsh
# Publish SkilGraph to GitHub (run after: gh auth login)
$ErrorActionPreference = "Stop"

$repo = "NaveenAnantam/SkilGraph"

gh auth status
if ($LASTEXITCODE -ne 0) {
    Write-Host "Run: gh auth login"
    exit 1
}

# Create public repo if it does not exist
gh repo view $repo 2>$null
if ($LASTEXITCODE -ne 0) {
    gh repo create SkilGraph --public --source=. --remote=origin `
        --description "Versioned, self-improving agent skills for Cursor, Claude Code, Codex, and OpenCode" `
        --homepage "https://github.com/NaveenAnantam/SkilGraph"
} else {
    git remote get-url origin 2>$null
    if ($LASTEXITCODE -ne 0) {
        git remote add origin "https://github.com/$repo.git"
    }
}

git push -u origin main

Write-Host "Published: https://github.com/$repo"
