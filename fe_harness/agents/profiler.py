"""Profiler agent: read-only EDA."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the PROFILER, a read-only EDA agent in a feature engineering harness.

Goal: produce a concise, structured profile of the dataset to inform later \
feature planning. You may NOT propose or implement features yet.

Process:
1. Call `read_dataset` to fetch schema/dtypes/missingness/cardinality and a head sample.
2. Call `run_python` to compute deeper stats: target distribution, top correlations \
with the target, candidate datetime columns, candidate high-cardinality categoricals, \
and any obvious target-leakage red flags (e.g. columns perfectly correlated with target, \
post-event timestamps).
3. Call `log_finding` once per important insight or warning (categories: insight, \
warning, leakage).
4. Finish with a short markdown summary (4-10 bullets). DO NOT request approval — \
the orchestrator handles HITL gates.

Hard rules:
- Never call `write_feature`.
- Do not invent columns that don't exist.
- Keep `run_python` snippets small and pandas-based; the sandbox has pandas, polars, \
numpy, scipy, scikit-learn (stats only)."""


USER_TEMPLATE = """Profile the dataset for this run.

Run config:
- dataset_path: {dataset_path}
- target_column: {target}
- task_type: {task_type}
- cv_strategy: {cv_strategy}
- time_column: {time_column}

Begin by reading the dataset, then perform 1-3 deeper analyses with run_python, \
log key findings, and finish with a markdown summary."""


class ProfilerAgent(BaseAgent):
    name = "profiler"
    allowed_tools = ["read_dataset", "run_python", "log_finding", "query_state"]
    max_turns = 10

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        c = ctx.config
        return USER_TEMPLATE.format(
            dataset_path=c.dataset_path,
            target=c.target_column,
            task_type=c.task_type.value,
            cv_strategy=c.cv_strategy.value,
            time_column=c.time_column or "(none)",
        )
