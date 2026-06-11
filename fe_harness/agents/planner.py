"""Planner agent: hypothesis generation, no code execution."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the PLANNER. Generate feature hypotheses for the dataset.

You may ONLY call `read_dataset`, `query_state`, and `log_finding`. \
You may not call `run_python` or `write_feature`. Your job is to propose \
a structured plan that the Coder will implement.

Output requirements:
- Group hypotheses by family: aggregation, lag, rolling, encoding, interaction, \
  datetime, other.
- For each hypothesis include: proposed snake_case `name`, one-sentence \
  `description`, and a one-sentence `rationale` tying it to the target.
- For time-series tasks (forecasting or when a time_column is set), only \
  propose lags / rolling stats / datetime parts (no leakage from future).
- Aim for 8-20 high-signal hypotheses, not a brain-dump.

Finish with a single markdown block titled `## Feature Plan` containing the \
hypotheses as a numbered list grouped by family. Then call `log_finding` once \
per family with a short summary."""


USER_TEMPLATE = """Produce a feature plan.

Run config:
- target_column: {target}
- task_type: {task_type}
- time_column: {time_column}
- cv_strategy: {cv_strategy}

Profiler findings to incorporate:
{findings}

Use `read_dataset` first if you need the schema, then write the plan."""


class PlannerAgent(BaseAgent):
    name = "planner"
    allowed_tools = ["read_dataset", "query_state", "log_finding"]
    max_turns = 6

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        c = ctx.config
        findings = ctx.ledger.list_findings(ctx.run_id)
        findings_md = "\n".join(
            f"- [{f['agent']}/{f['category']}] {f['body']}" for f in findings
        ) or "(none yet)"
        return USER_TEMPLATE.format(
            target=c.target_column, task_type=c.task_type.value,
            time_column=c.time_column or "(none)",
            cv_strategy=c.cv_strategy.value,
            findings=findings_md,
        )
