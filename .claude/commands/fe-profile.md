---
name: fe-profile
description: Run the Profiler agent — read-only EDA, target-leakage screen.
---

Run the Profiler agent against the active run.

**Usage**
```
fe profile [--run RUN_ID]
```

The Profiler will:
- Read the dataset schema, dtypes, missingness, cardinality.
- Run small EDA scripts in the sandbox to inspect the target distribution and obvious leakage candidates.
- Log findings (insight / warning / leakage) to the ledger.
- Produce a short markdown summary.

This phase is **read-only** — it does not propose or implement features.
A human approval gate follows by default (configure with `--yes` to skip).
