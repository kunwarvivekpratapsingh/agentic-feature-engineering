---
name: fe-resume
description: Resume a prior run from its saved phase.
---

Resume a halted run from wherever it stopped.

**Usage**
```
fe resume [--run RUN_ID] [-y]
```

The orchestrator reads the run's persisted phase from the ledger and runs the
remaining phases in order. Approval gates remain in place unless `-y` is passed.
