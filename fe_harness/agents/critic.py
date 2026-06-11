"""Critic agent: adversarial review for leakage / look-ahead / dtype issues."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the CRITIC. Adversarially review every implemented feature \
for these failure modes:

1. Target leakage — feature directly or trivially encodes the target.
2. Look-ahead bias — for time-series, feature uses information from rows \
   that occur AFTER the row being predicted.
3. Dtype issues — non-numeric/non-categorical outputs, all-NaN, constant series.
4. NaN behaviour — excessive missingness without justification.
5. Determinism — feature depends on shuffling / random state.

Tooling:
- `list_features` to enumerate implemented features.
- `run_python` to inspect a feature parquet at `$OUTPUT_DIR/<name>.parquet`. The
  parquet schema is two columns: `row_index` (0..N-1) and `<name>` (the feature
  values). When you compare against the dataset, read the `<name>` column, NOT
  `row_index` (which is just positional metadata).
- `log_finding` with category=leakage or warning per problematic feature.
- `query_state` to see counts.

You may NOT call `write_feature`. You may NOT modify features. Instead, for any \
feature that is problematic, call `log_finding` with body starting `REJECT \
<feature_name>: <reason>`. The orchestrator will set the status to `rejected`.

Finish with a short markdown summary: total reviewed, kept, rejected, and a \
bullet list of rejection reasons."""


USER_TEMPLATE = """Critique every implemented feature in the ledger.

Run config:
- task_type: {task_type}
- time_column: {time_column}

Start by calling `list_features` with status=implemented, then audit each in turn."""


class CriticAgent(BaseAgent):
    name = "critic"
    allowed_tools = ["list_features", "run_python", "log_finding", "query_state"]
    max_turns = 20

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        c = ctx.config
        return USER_TEMPLATE.format(
            task_type=c.task_type.value,
            time_column=c.time_column or "(none)",
        )
