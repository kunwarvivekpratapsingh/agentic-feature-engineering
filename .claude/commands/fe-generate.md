---
name: fe-generate
description: Run the Coder agent — implement features in sandbox, persist artifacts.
---

Run the Coder agent against the active run.

**Usage**
```
fe generate [--run RUN_ID]
```

For each hypothesis in the plan, the Coder calls `write_feature` with `name`, `family`,
`description`, `rationale`, and a deterministic pandas/numpy `code` body. The harness:
1. Wraps the code with dataset loading + `save(series)`.
2. Runs it in the Docker sandbox (subprocess fallback when Docker is unavailable).
3. Persists `<name>.parquet` to `.fe/artifacts/<run_id>/` and records the feature in the ledger.

Features that fail to materialise are marked `rejected` and surfaced for the Critic.
