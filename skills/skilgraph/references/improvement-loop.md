# Improvement loop

## When to log

Log an issue **during or immediately after** skill use when:

| Type | Meaning | Example |
|------|---------|---------|
| `gap` | Missing step or reference | "No guidance for Windows paths" |
| `correction` | Wrong instruction | "Step 3 command is outdated" |
| `friction` | Works but slow/confusing | "Too many subagent dispatches" |
| `suggestion` | Optional enhancement | "Add `--dry-run` example" |
| `praise` | What worked (for retention) | "Fast path saved tokens" |

```bash
skilgraph log <skill> --type gap \
  --summary "..." \
  --wrapper cursor \
  --step "Step 2" \
  --expected "..." \
  --actual "..."
```

## Review workflow

When open actionable issues ≥ threshold (default 3):

```bash
skilgraph review <skill>
```

Review output groups issues by type and wrapper. If revision is recommended:

```bash
skilgraph improve <skill>       # draft plan
# ... edit SKILL.md / references/ ...
skilgraph resolve <skill> ISS-0001 --action skill_revision --notes "..."
skilgraph improve <skill> --apply # bump version
skilgraph sync --target all
```

## Revision principles

1. **Fix the skill, not the conversation** — changes must help the next invocation
2. **Prefer references** — add detail to `references/`, keep SKILL.md lean
3. **One issue → one change** — traceability via `issue_ids` in changelog
4. **Resolve issues** — don't leave stale open issues after fixing

## Agent-driven improvement

When `skilgraph improve` returns a plan, the agent should:

1. Read each plan item and the linked issue JSON
2. Edit the minimum files to address root cause
3. Resolve each issue with appropriate `--action`
4. Apply version bump only after edits land
