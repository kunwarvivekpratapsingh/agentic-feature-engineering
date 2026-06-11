---
name: fe-approve
description: Resolve pending human-in-the-loop approvals.
---

List pending approvals for the active run and resolve them interactively.

**Usage**
```
fe approve [--run RUN_ID] [--all]
```

For each pending approval, the CLI shows the prompt and asks for a decision:
`approve | reject | edit` (with an optional note). All decisions are written to the
SQLite ledger and the JSONL trace.

Use `--all` to approve every pending gate in one shot (useful in CI / non-interactive runs).
