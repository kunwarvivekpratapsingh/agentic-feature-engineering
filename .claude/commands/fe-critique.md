---
name: fe-critique
description: Run the Critic agent — adversarial review for leakage and look-ahead bias.
---

Run the Critic agent against the active run.

**Usage**
```
fe critique [--run RUN_ID]
```

The Critic audits every implemented feature for:
- Target leakage (direct or trivial encoding of the target)
- Look-ahead bias (only enforced when `time_column` is set)
- Dtype issues, all-NaN, constant series
- Non-determinism

Findings beginning with `REJECT <name>: <reason>` flip the feature's status to `rejected`.
A human approval gate follows by default.
