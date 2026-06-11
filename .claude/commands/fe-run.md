---
name: fe-run
description: Orchestrate the full loop (profile → plan → generate → critique → rank → report) with approval gates.
---

Run the full feature-engineering pipeline end-to-end.

**Usage**
```
fe run [--run RUN_ID] [-y]
```

Phases (in order):
1. **profile** — read-only EDA
2. **plan** — feature hypotheses (gated: approval required)
3. **generate** — implement features in sandbox
4. **critique** — adversarial review (gated: approval required)
5. **rank** — deterministic scoring + redundancy pruning
6. **report** — markdown + JSON report

Approval gates pause the run after `profile`, `plan`, and `critique`.
Pass `-y` to auto-approve every gate (CI mode).

A halted run can be resumed at any time with `/fe-resume`.
