---
name: fe-trace
description: View token usage, tool calls, agent transitions, costs.
---

Render the JSONL trace for the active run as a table.

**Usage**
```
fe trace [--run RUN_ID] [--tail N]
```

Columns: `turn | agent | event | input_tokens | output_tokens | latency_ms | $ | info`.

Useful for debugging agent loops, comparing tool-call patterns across runs, and
seeing exactly where tokens and dollars went.
