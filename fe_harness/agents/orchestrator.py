"""Orchestrator: drives phase transitions, owns the state machine."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..config import FEConfig
from ..llm import AgentResult, LLMClient
from ..memory import FeatureLedger
from ..sandbox import Sandbox
from ..state import Phase, StateMachine
from ..trace import TraceWriter
from .base import AgentRunCtx
from .coder import CoderAgent
from .critic import CriticAgent
from .evaluator import EvaluatorAgent
from .planner import PlannerAgent
from .profiler import ProfilerAgent


_REJECT_RE = re.compile(r"REJECT\s+([a-zA-Z_][a-zA-Z0-9_]{0,63})\s*:", re.MULTILINE)


@dataclass
class PhaseOutput:
    phase: Phase
    final_text: str
    usage_tokens: int
    cost_usd: float


class Orchestrator:
    """Drives one run through the phase pipeline.

    Each phase method is idempotent: it advances to the next phase only on
    success. Approval gates are NOT enforced here — the CLI consults
    `state.needs_approval()` and either prompts the user inline or, when
    invoked non-interactively, halts and asks for `/fe-approve`.
    """

    def __init__(self, root: Path, run_id: str):
        self.root = Path(root)
        self.run_id = run_id
        self.ledger = FeatureLedger(self.root / ".fe" / "ledger.sqlite")
        self.trace = TraceWriter(
            self.root / ".fe" / "traces" / f"{run_id}.jsonl",
            run_id=run_id,
        )
        run = self.ledger.get_run(run_id)
        if not run:
            raise RuntimeError(f"Run {run_id} not found")
        self.config = FEConfig(**json.loads(run.config_json))
        self.llm = LLMClient(model=self.config.model)
        self.sandbox = Sandbox(
            image=self.config.sandbox.image,
            timeout_s=self.config.sandbox.timeout_s,
            memory_mb=self.config.sandbox.memory_mb,
            network=self.config.sandbox.network,
        )
        self.state = StateMachine(self.ledger, run_id)

    # --------------------------------------------------------------- helpers
    def _ctx(self) -> AgentRunCtx:
        return AgentRunCtx(
            root=self.root, config=self.config, run_id=self.run_id,
            ledger=self.ledger, sandbox=self.sandbox, trace=self.trace,
            llm=self.llm,
        )

    def _phase_output(self, phase: Phase, result: AgentResult) -> PhaseOutput:
        self.trace.write("phase_transition", "orchestrator",
                         {"phase": phase.value,
                          "tokens": result.usage.total_tokens,
                          "cost_usd": round(result.usage.cost_usd, 6)})
        return PhaseOutput(
            phase=phase, final_text=result.final_text,
            usage_tokens=result.usage.total_tokens,
            cost_usd=result.usage.cost_usd,
        )

    # ----------------------------------------------------------- phase: init
    def phase_init(self) -> PhaseOutput:
        self.state.set_phase(Phase.INIT)
        self.trace.write("phase_transition", "orchestrator",
                         {"phase": "init"})
        return PhaseOutput(Phase.INIT, "initialised", 0, 0.0)

    # -------------------------------------------------------- phase: profile
    def phase_profile(self) -> PhaseOutput:
        self.state.set_phase(Phase.PROFILE)
        agent = ProfilerAgent()
        result = agent.run(self._ctx())
        # Persist summary as a finding so later phases can quote it.
        self.ledger.add_finding(
            self.run_id, "profiler", "summary",
            result.final_text[:8000] or "(no summary)",
        )
        # Persist last summary in run state.
        self._store_state({"profile_summary": result.final_text})
        return self._phase_output(Phase.PROFILE, result)

    # ----------------------------------------------------------- phase: plan
    def phase_plan(self) -> PhaseOutput:
        self.state.set_phase(Phase.PLAN)
        agent = PlannerAgent()
        result = agent.run(self._ctx())
        self.ledger.add_finding(
            self.run_id, "planner", "summary",
            result.final_text[:8000] or "(no plan)",
        )
        self._store_state({"plan_text": result.final_text})
        return self._phase_output(Phase.PLAN, result)

    # ------------------------------------------------------- phase: generate
    def phase_generate(self) -> PhaseOutput:
        self.state.set_phase(Phase.GENERATE)
        plan_text = self._load_state().get("plan_text", "")
        agent = CoderAgent()
        result = agent.run(self._ctx(), plan_text=plan_text)
        self._store_state({"generate_summary": result.final_text})
        return self._phase_output(Phase.GENERATE, result)

    # ------------------------------------------------------- phase: critique
    def phase_critique(self) -> PhaseOutput:
        self.state.set_phase(Phase.CRITIQUE)
        agent = CriticAgent()
        result = agent.run(self._ctx())

        # Parse REJECT directives from findings + final text → flip statuses.
        rejected: set[str] = set()
        for line in (result.final_text or "").splitlines():
            for m in _REJECT_RE.finditer(line):
                rejected.add(m.group(1))
        for f in self.ledger.list_findings(self.run_id):
            if f["agent"] == "critic":
                for m in _REJECT_RE.finditer(f["body"] or ""):
                    rejected.add(m.group(1))
        for name in rejected:
            rec = self.ledger.get_feature_by_name(self.run_id, name)
            if rec and rec.status != "rejected":
                self.ledger.update_feature(rec.id, status="rejected")

        self._store_state({
            "critique_summary": result.final_text,
            "critic_rejected": sorted(rejected),
        })
        return self._phase_output(Phase.CRITIQUE, result)

    # ----------------------------------------------------------- phase: rank
    def phase_rank(self) -> PhaseOutput:
        self.state.set_phase(Phase.RANK)
        agent = EvaluatorAgent()
        out = agent.run(config=self.config, run_id=self.run_id,
                        ledger=self.ledger, trace=self.trace)
        self._store_state({"rank_summary": json.dumps(out)})
        return PhaseOutput(Phase.RANK, json.dumps(out), 0, 0.0)

    # --------------------------------------------------------- phase: report
    def phase_report(self) -> PhaseOutput:
        from ..report import generate_report
        self.state.set_phase(Phase.REPORT)
        md_path, json_path = generate_report(
            self.root, self.run_id, self.config, self.ledger
        )
        self.trace.write("report_generated", "orchestrator",
                         {"markdown": str(md_path), "json": str(json_path)})
        self._store_state({"report_md": str(md_path),
                           "report_json": str(json_path)})
        self.state.set_phase(Phase.DONE)
        self.ledger.update_run(self.run_id, status="complete")
        return PhaseOutput(Phase.REPORT, f"wrote {md_path}", 0, 0.0)

    # ----------------------------------------------------------------- state
    def _load_state(self) -> dict:
        run = self.ledger.get_run(self.run_id)
        try:
            return json.loads(run.state_json) if run else {}
        except Exception:
            return {}

    def _store_state(self, patch: dict) -> None:
        cur = self._load_state()
        cur.update(patch)
        self.ledger.update_run(self.run_id, state_json=json.dumps(cur))
