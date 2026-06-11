"""Agent base class. Each agent owns a name, system prompt, allowed tools."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..config import FEConfig
from ..llm import AgentResult, LLMClient
from ..memory import FeatureLedger
from ..sandbox import Sandbox
from ..tools.builtins import ToolContext
from ..tools.registry import build_registry
from ..trace import TraceWriter


@dataclass
class AgentRunCtx:
    root: Path
    config: FEConfig
    run_id: str
    ledger: FeatureLedger
    sandbox: Sandbox
    trace: TraceWriter
    llm: LLMClient


class BaseAgent:
    name: str = "agent"
    allowed_tools: list[str] = []
    max_turns: int = 12

    def system_prompt(self, ctx: AgentRunCtx) -> str:
        raise NotImplementedError

    def user_prompt(self, ctx: AgentRunCtx, **kw) -> str:
        raise NotImplementedError

    def run(self, ctx: AgentRunCtx, **kw) -> AgentResult:
        tctx = ToolContext(
            root=ctx.root, config=ctx.config, run_id=ctx.run_id,
            ledger=ctx.ledger, sandbox=ctx.sandbox, trace=ctx.trace,
            agent=self.name,
        )
        reg = build_registry(tctx, self.allowed_tools)
        result = ctx.llm.run_agent(
            agent_name=self.name,
            run_id=ctx.run_id,
            system_prompt=self.system_prompt(ctx),
            user_prompt=self.user_prompt(ctx, **kw),
            tools=reg.specs(),
            tool_handlers=reg.handlers(),
            trace=ctx.trace,
            budget_tokens=ctx.config.budget.max_tokens,
            budget_cost=ctx.config.budget.max_cost_usd,
            session_id=f"{ctx.run_id}:{self.name}",
        )
        # Roll usage into the run record
        ctx.ledger.add_tokens_cost(
            ctx.run_id, result.usage.total_tokens, result.usage.cost_usd
        )
        ctx.trace.write(
            "agent_done", self.name,
            {"final_text_chars": len(result.final_text or ""),
             "tool_calls": len(result.tool_calls),
             "stopped_reason": result.stopped_reason},
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            cost_usd=round(result.usage.cost_usd, 6),
        )
        return result
