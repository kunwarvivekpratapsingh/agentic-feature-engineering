---
name: fe-rank
description: Evaluator — quantitative ranking via MI, shuffle-baseline corr, fold stability, redundancy.
---

Run the deterministic Evaluator against the active run.

**Usage**
```
fe rank [--run RUN_ID]
```

For every implemented (non-rejected) feature, the Evaluator computes:
- **Mutual information** with the target (`mutual_info_classif` / `mutual_info_regression`).
- **|Pearson correlation|** with the target and a **shuffle-baseline correlation**; the difference is the `corr_lift`.
- **Fold stability**: per-fold |corr| under the configured CV strategy (`kfold` or `time_based`).
- **Redundancy pruning**: pairwise |corr| ≥ 0.95 against higher-scoring kept features marks the feature as redundant.

A `composite` score = `0.5·MI + 0.3·corr_lift + 0.2·stability − 0.1·nan_ratio` drives the rank.

No LLM is invoked — ranking is fully deterministic.
