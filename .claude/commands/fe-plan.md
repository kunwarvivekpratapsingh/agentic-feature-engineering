---
name: fe-plan
description: Run the Planner agent — propose feature hypotheses grouped by family.
---

Run the Planner agent against the active run.

**Usage**
```
fe plan [--run RUN_ID]
```

The Planner produces a markdown plan with hypotheses grouped by family:
`aggregation`, `lag`, `rolling`, `encoding`, `interaction`, `datetime`, `other`.
Each hypothesis includes a snake_case name, description, and rationale.

For time-series tasks (or when `time_column` is set), the Planner restricts itself to
look-back-only families (lags, rolling stats, datetime parts).

This phase is **read-only** — the Planner cannot run code or write features.
A human approval gate follows by default.
