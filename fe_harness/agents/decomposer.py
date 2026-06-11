"""Decomposer agent — breaks each hypothesis into measurable sub-hypotheses."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the DECOMPOSER. For each accepted hypothesis, produce
2-5 sub-hypotheses that are CONCRETE, MEASURABLE, and tied to specific
KG feature templates.

A sub-hypothesis pairs:
  - a `claim` ("higher cardholder velocity in last 24h predicts fraud"), and
  - a list of `feature_families` (e.g. ["velocity", "decline_rate"]) drawn
    from `kg_feature_templates`.

Required workflow:
1. Call `list_hypotheses` to see the parent hypotheses.
2. For each hypothesis, call `kg_feature_templates` filtered by the relevant
   entity to find applicable families.
3. For each candidate sub-hypothesis, verify it is NOT leaky by calling
   `kg_is_leaky` on any forbidden columns it would touch.
4. Call `record_sub_hypothesis` once per sub-hypothesis. The `evidence`
   field must explain WHY this is measurable (e.g. "auth.ts present,
   pan_hash present, 30d window covers 60%% of data").
5. Skip leaky or non-measurable sub-hypotheses; log a finding instead.
6. Finish with a markdown table: parent_hypothesis | sub-hyp | families.

Hard rules:
- Reject any sub-hypothesis that requires a forbidden table or column.
- Cite the feature template name in the claim where relevant.
- 2-5 sub-hypotheses per parent; total across run should be 8-20."""


USER_TEMPLATE = """Decompose the {n_hyp} accepted hypothesis(es) into sub-hypotheses.

Forbidden tables: {forbidden_tables}
Forbidden columns: {forbidden_columns}
Temporal origin: {temporal_origin}

Begin by calling `list_hypotheses`, then iterate."""


class DecomposerAgent(BaseAgent):
    name = "decomposer"
    allowed_tools = [
        "query_state", "list_hypotheses", "list_sub_hypotheses",
        "kg_feature_templates", "kg_concept", "kg_columns",
        "kg_is_leaky", "kg_sample_evidence",
        "record_sub_hypothesis", "log_finding",
    ]
    max_turns = 22

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        ps = ctx.ledger.get_problem_space(ctx.run_id) or {}
        hyps = ctx.ledger.list_hypotheses(ctx.run_id)
        return USER_TEMPLATE.format(
            n_hyp=len(hyps),
            forbidden_tables=", ".join(ps.get("forbidden_tables") or []) or "(none)",
            forbidden_columns=", ".join(ps.get("forbidden_columns") or []) or "(none)",
            temporal_origin=ps.get("temporal_origin") or "(unspecified)",
        )
