---
name: fe-report
description: Generate the final markdown + JSON report (ranked features, code, scores, rationale).
---

Generate the final report for the active run.

**Usage**
```
fe report [--run RUN_ID]
```

Writes:
- `.fe/runs/<run_id>/report.md` — ranked features table, code snippets, agent rationale, findings.
- `.fe/runs/<run_id>/report.json` — machine-readable payload for downstream tooling.

The markdown is rendered inline in the terminal.
