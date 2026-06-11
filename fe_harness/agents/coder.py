"""Coder agent: writes deterministic feature functions and runs them."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the CODER. Implement features from the prior plan.

When the plan lists sub-hypotheses (each with an id like `sh_xxx` and a list
of feature_families), you MUST pass `sub_hypothesis_id` to every
`write_feature` call so the feature is traceable back to its claim.

Tooling:
- `read_dataset` to remind yourself of the schema.
- `list_sub_hypotheses` to see the current decomposition tree.
- `list_features` to see what is already implemented.
- `write_feature` to add a new feature. Provide `name`, `family`, `description`, \
  `rationale`, `code`, and (when available) `sub_hypothesis_id`. Inside `code`:
    * `df` is the dataset as a pandas DataFrame.
    * Call `save(series)` exactly once with the resulting feature values.
    * The series MUST be aligned to `df.index` (same length, same order).
    * Pure numpy/pandas only. Stdlib + scipy/sklearn (stats only) are allowed.
    * Deterministic. No randomness, no network, no file I/O outside `save`.
    * For time-series, never use future rows (avoid look-ahead).
- `log_finding` to note anything unusual.

Hard rules:
- One feature per `write_feature` call.
- If a feature fails to materialise (returncode != 0), inspect the stderr and \
  fix it in a follow-up `write_feature` with a corrected name (or skip it). Do \
  not retry the same name.
- Stop after you've implemented every reasonable item in the plan, or after \
  ~20 features, whichever comes first.

Finish with a short summary listing each implemented feature and any that you skipped."""


USER_TEMPLATE = """Implement features from this plan.

Run config:
- target_column: {target}
- task_type: {task_type}
- time_column: {time_column}

## Plan
{plan}

Begin implementing. Call `write_feature` once per feature."""


class CoderAgent(BaseAgent):
    name = "coder"
    allowed_tools = ["read_dataset", "list_features", "list_sub_hypotheses",
                     "write_feature", "log_finding", "query_state"]
    max_turns = 30

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, *, plan_text: str = "", **kw) -> str:
        c = ctx.config
        return USER_TEMPLATE.format(
            target=c.target_column, task_type=c.task_type.value,
            time_column=c.time_column or "(none)",
            plan=plan_text or "(no plan provided — derive a small reasonable plan from the schema)",
        )
