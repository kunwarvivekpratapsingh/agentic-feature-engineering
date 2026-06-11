"""GPT-5.2 client wrapper with tool-calling loop + token/cost accounting."""
from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from emergentintegrations.llm.chat import (
    ChatResponse,
    LlmChat,
    ToolCall,
    UserMessage,
)

from .trace.writer import StopWatch, TraceWriter


# Rough $/1k token pricing. Override via env if needed.
DEFAULT_PRICING: dict[str, tuple[float, float]] = {
    # model: (input $/1k, output $/1k)
    "gpt-5.2":     (0.00125, 0.01000),
    "gpt-5.4":     (0.00200, 0.01200),
    "gpt-5.4-mini": (0.00040, 0.00200),
    "gpt-5":       (0.00125, 0.01000),
    "gpt-5-mini":  (0.00025, 0.00200),
    "gpt-4o":      (0.00250, 0.01000),
    "gpt-4o-mini": (0.00015, 0.00060),
}


def _pricing(model: str) -> tuple[float, float]:
    return DEFAULT_PRICING.get(model, (0.00125, 0.01000))


@dataclass
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    calls: int = 0

    def add(self, in_t: int, out_t: int, cost: float) -> None:
        self.input_tokens += in_t
        self.output_tokens += out_t
        self.cost_usd += cost
        self.calls += 1

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class AgentResult:
    final_text: str
    tool_calls: list[dict] = field(default_factory=list)
    usage: LLMUsage = field(default_factory=LLMUsage)
    stopped_reason: str = "complete"  # complete | budget | error | max_turns


class BudgetExceeded(Exception):
    pass


class LLMClient:
    """Wraps emergentintegrations.LlmChat with a synchronous tool-call loop."""

    def __init__(self, model: str = "gpt-5.2",
                 api_key: Optional[str] = None,
                 max_turns: int = 16):
        self.model = model
        self.api_key = api_key or os.environ.get("EMERGENT_LLM_KEY")
        if not self.api_key:
            raise RuntimeError(
                "EMERGENT_LLM_KEY not set. Add it to .env or export it."
            )
        self.max_turns = max_turns
        self._in_price, self._out_price = _pricing(model)

    # -------------------------------------------------------- main entrypoint
    def run_agent(
        self,
        *,
        agent_name: str,
        run_id: str,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict],
        tool_handlers: dict[str, Callable[[dict], dict]],
        trace: TraceWriter,
        budget_tokens: int = 200_000,
        budget_cost: float = 2.50,
        session_id: Optional[str] = None,
    ) -> AgentResult:
        """Synchronous wrapper around the async tool-calling loop."""
        return asyncio.run(self._run_agent_async(
            agent_name=agent_name, run_id=run_id,
            system_prompt=system_prompt, user_prompt=user_prompt,
            tools=tools, tool_handlers=tool_handlers, trace=trace,
            budget_tokens=budget_tokens, budget_cost=budget_cost,
            session_id=session_id,
        ))

    async def _run_agent_async(
        self,
        *,
        agent_name: str,
        run_id: str,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict],
        tool_handlers: dict[str, Callable[[dict], dict]],
        trace: TraceWriter,
        budget_tokens: int = 200_000,
        budget_cost: float = 2.50,
        session_id: Optional[str] = None,
    ) -> AgentResult:
        """Run an agent until it stops calling tools (or budget exhausted)."""

        chat = (
            LlmChat(
                api_key=self.api_key,
                session_id=session_id or f"{run_id}:{agent_name}",
                system_message=system_prompt,
            )
            .with_model("openai", self.model)
            .with_tools(tools=tools, tool_choice="auto")
        )

        usage = LLMUsage()
        all_tool_calls: list[dict] = []
        final_text = ""
        stopped = "complete"

        # Initial user message
        user_msg: Optional[UserMessage] = UserMessage(text=user_prompt)
        trace.write(
            "agent_start", agent_name,
            {"system_hash": TraceWriter.hash_prompt(system_prompt),
             "user_hash": TraceWriter.hash_prompt(user_prompt),
             "tools": [t["function"]["name"] for t in tools]},
            prompt_hash=TraceWriter.hash_prompt(system_prompt + user_prompt),
        )

        for turn in range(1, self.max_turns + 1):
            trace.next_turn()
            with StopWatch() as sw:
                try:
                    resp: ChatResponse = await chat.send_message_with_tools(user_msg)
                except Exception as e:
                    trace.write("error", agent_name, {"error": str(e)})
                    return AgentResult(final_text="", usage=usage,
                                       tool_calls=all_tool_calls,
                                       stopped_reason="error")

            in_t = resp.usage.input_tokens if resp.usage else 0
            out_t = resp.usage.output_tokens if resp.usage else 0
            cost = (in_t / 1000.0) * self._in_price + (out_t / 1000.0) * self._out_price
            usage.add(in_t, out_t, cost)

            trace.write(
                "agent_message", agent_name,
                {"content": (resp.content or "")[:4000],
                 "finish_reason": resp.finish_reason,
                 "tool_call_count": len(resp.tool_calls or [])},
                input_tokens=in_t, output_tokens=out_t,
                cost_usd=round(cost, 6), latency_ms=sw.ms,
            )

            if usage.total_tokens > budget_tokens or usage.cost_usd > budget_cost:
                stopped = "budget"
                final_text = resp.content or ""
                trace.write("budget_exceeded", agent_name,
                            {"tokens": usage.total_tokens,
                             "cost_usd": round(usage.cost_usd, 4)})
                break

            tool_calls = resp.tool_calls or []
            if not tool_calls:
                final_text = resp.content or ""
                break

            # Execute each tool call, feed results back.
            for tc in tool_calls:
                tc_dict = {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                all_tool_calls.append(tc_dict)
                trace.write("tool_call", agent_name,
                            {"tool": tc.name, "arguments": tc.arguments,
                             "tool_call_id": tc.id})

                handler = tool_handlers.get(tc.name)
                if handler is None:
                    result = {"error": f"unknown tool '{tc.name}'"}
                else:
                    with StopWatch() as tsw:
                        try:
                            result = handler(tc.arguments or {})
                        except Exception as e:
                            result = {"error": f"{type(e).__name__}: {e}"}
                    trace.write("tool_result", agent_name,
                                {"tool": tc.name,
                                 "result": _truncate_payload(result),
                                 "tool_call_id": tc.id},
                                latency_ms=tsw.ms)

                chat.add_tool_result(tc.id, json.dumps(result, default=str)[:30_000])

            # next loop iteration sends no new user msg (continues tool loop)
            user_msg = None
        else:
            stopped = "max_turns"
            final_text = ""

        return AgentResult(
            final_text=final_text,
            tool_calls=all_tool_calls,
            usage=usage,
            stopped_reason=stopped,
        )


def _truncate_payload(obj: Any, limit: int = 4000) -> Any:
    try:
        s = json.dumps(obj, default=str)
    except Exception:
        return str(obj)[:limit]
    if len(s) <= limit:
        return obj
    return {"_truncated": True, "head": s[:limit]}
