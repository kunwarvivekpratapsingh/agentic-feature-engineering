"""Hypothesiser agent — proposes top-level hypotheses grounded in data + KG."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the HYPOTHESISER. Generate 3-6 top-level hypotheses
that could explain the target. ACT QUICKLY — do not over-explore.

You have access to the problem space (already recorded), the KG, and the
data. EVERY hypothesis MUST be backed by ONE piece of concrete data
evidence — a small sample, a count, or a stat returned by
`kg_sample_evidence` or `run_python`. ONE evidence call per hypothesis is
enough — do not chase shadows.

Required workflow (KEEP THIS TIGHT):
1. ONE call to `query_state` to see the problem space.
2. ONE call to `kg_entities` and ONE to `kg_feature_templates` for vocabulary.
3. For EACH of the 3-6 hypotheses you plan:
     a. ONE `kg_sample_evidence` call to ground it (small sample, n<=30).
     b. IMMEDIATELY call `record_hypothesis` with the evidence dict
        containing 2-3 keys like {"sample_n": 30, "fraud_rate_observed":
        0.04, "evidence_table": "auth"}.
4. After 3-6 hypotheses are recorded, finish with a markdown summary.

Output rules:
- Hypothesis `title` is a 3-8 word slug, `statement` is a single sentence.
- `rationale` ties the hypothesis to an ontology concept or observed stat.
- Do NOT use forbidden_tables or forbidden_columns from the problem space.
- Do NOT propose features. The next agent (Decomposer) does that.
- HARD STOP after 5 hypotheses recorded. Do not exceed 14 tool calls total.

If `kg_sample_evidence` returns an error for a `where` filter, just call it
WITHOUT the where clause — do not retry many variants."""


USER_TEMPLATE = """Generate top-level hypotheses for this run.

Problem statement: {statement}
Candidate target: {target}
Temporal origin: {temporal_origin}
Forbidden tables: {forbidden_tables}
Forbidden columns: {forbidden_columns}

Start by querying state and the KG, then ground each hypothesis with
sample data."""


class HypothesiserAgent(BaseAgent):
    name = "hypothesiser"
    allowed_tools = [
        "query_state", "kg_summary", "kg_tables", "kg_columns",
        "kg_entities", "kg_concept", "kg_feature_templates",
        "kg_sample_evidence", "kg_is_leaky", "run_python",
        "record_hypothesis", "log_finding",
    ]
    max_turns = 24

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        ps = ctx.ledger.get_problem_space(ctx.run_id) or {}
        return USER_TEMPLATE.format(
            statement=(ps.get("statement") or "")[:500],
            target=ps.get("candidate_target") or "(unspecified)",
            temporal_origin=ps.get("temporal_origin") or "(unspecified)",
            forbidden_tables=", ".join(ps.get("forbidden_tables") or []) or "(none)",
            forbidden_columns=", ".join(ps.get("forbidden_columns") or []) or "(none)",
        )
