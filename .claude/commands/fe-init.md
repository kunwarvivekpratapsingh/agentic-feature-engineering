---
name: fe-init
description: Scaffold a new feature-engineering project; register dataset, target, task type, CV strategy.
---

Initialise a feature-engineering project in the current repository.

**Usage**
```
fe init --dataset PATH --target COL [--task classification|regression|forecasting] \
        [--cv kfold|time_based] [--time-col COL] [--folds 5] [--model gpt-5.2]
```

When invoked from Claude Code, ask the user for:
1. The dataset path (CSV or Parquet).
2. The target column name.
3. The task type (default: classification).
4. The CV strategy (default: kfold). If the task is `forecasting`, default to `time_based` and ask for the time column.

Then execute:
```bash
fe init --dataset <path> --target <col> --task <task> --cv <cv> [--time-col <col>]
```

The command creates `.fe/config.yaml`, the SQLite ledger, and a fresh run id.
Next: `/fe-profile` or `/fe-run`.
