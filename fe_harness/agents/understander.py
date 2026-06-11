"""Understander agent — turns problem statement + dataset registry + KG
into a structured Problem Space."""
from __future__ import annotations

from .base import AgentRunCtx, BaseAgent


SYSTEM = """You are the UNDERSTANDER, the first reasoning agent in the harness.

Your job is to convert a free-text problem statement plus a multi-table dataset
registry into a STRUCTURED PROBLEM SPACE — the foundation for everything
downstream.

You have access to a knowledge graph (KG) of the registered tables, their
columns, foreign keys, and a domain ontology. USE THESE TOOLS to ground your
reasoning in real data, not guesses.

Required workflow:
1. Call `kg_summary` to see what's in the schema graph.
2. Call `kg_tables` to inspect the registered datasets and their roles.
3. Call `kg_leakage_hazards` with the most relevant hazard key (e.g.
   "fraud_at_auth_time") to retrieve the forbidden tables/columns rules.
4. Call `kg_sample_evidence` on the FACT table to see real sample rows
   that ground your understanding.
5. (Optional) Call `kg_entities` for the entity vocabulary, `kg_concept`
   for specific concepts mentioned in the problem.
6. Call `record_problem_space` ONCE with the structured output.
7. Finish with a 4-8 bullet markdown summary.

Hard rules:
- The `evidence` field in `record_problem_space` MUST be non-empty and
  include sample rows or stats obtained via tool calls — speculation is
  rejected.
- `temporal_origin` is the column that defines "the moment of decision"
  (e.g. `auth.ts`).
- `forbidden_tables` and `forbidden_columns` are copied from
  `kg_leakage_hazards` — do not paraphrase.
- Do NOT propose features. That is a later phase.
"""


USER_TEMPLATE = """Problem statement from the scientist:

\"\"\"{problem_statement}\"\"\"

Registry overview:
- {n_datasets} tables registered, ontology = `{ontology}`.
- Roles present: {roles}.
- Suggested hazard key: `{hazard_key}`.

Build the problem space now. Call the tools above in order, then call
`record_problem_space`."""


class UnderstanderAgent(BaseAgent):
    name = "understander"
    allowed_tools = [
        "kg_summary", "kg_tables", "kg_entities", "kg_concept",
        "kg_leakage_hazards", "kg_sample_evidence", "kg_columns",
        "record_problem_space", "log_finding", "query_state",
    ]
    max_turns = 14

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        return SYSTEM

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        ds = ctx.ledger.list_datasets(ctx.run_id)
        roles = sorted({d["role"] for d in ds if d.get("role")})
        return USER_TEMPLATE.format(
            problem_statement=ctx.config.problem_statement or
                              "(no problem statement provided)",
            n_datasets=len(ds),
            ontology=ctx.config.ontology,
            roles=", ".join(roles) or "(none)",
            hazard_key="fraud_at_auth_time" if ctx.config.ontology == "payments"
                       else "default_hazard",
        )
