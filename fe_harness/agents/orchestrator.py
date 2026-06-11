"""Orchestrator: drives phase transitions, owns the state machine."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..config import FEConfig
from ..datasets import Registry, profile_registry
from ..kg import Ontology, build_graph, persist_graph
from ..llm import AgentResult, LLMClient
from ..memory import FeatureLedger
from ..sandbox import Sandbox
from ..state import Phase, StateMachine
from ..trace import TraceWriter
from .base import AgentRunCtx
from .coder import CoderAgent
from .critic import CriticAgent
from .decomposer import DecomposerAgent
from .evaluator import EvaluatorAgent
from .hypothesiser import HypothesiserAgent
from .planner import PlannerAgent
from .profiler import ProfilerAgent
from .understander import UnderstanderAgent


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

    # -------------------------------------------------------- phase: register
    def phase_register(self) -> PhaseOutput:
        """Load the registry YAML, profile every table, persist into ledger."""
        self.state.set_phase(Phase.REGISTER)
        if not self.config.registry_path:
            self.trace.write("phase_transition", "orchestrator",
                             {"phase": "register", "note": "single-table mode (no registry)"})
            return PhaseOutput(Phase.REGISTER, "single-table mode", 0, 0.0)
        reg = Registry.from_yaml(Path(self.config.registry_path))
        reg_dir = Path(self.config.registry_path).resolve().parent
        reg = profile_registry(reg, self.root, registry_dir=reg_dir)
        for d in reg.datasets:
            self.ledger.upsert_dataset(
                run_id=self.run_id, name=d.name, role=d.role, path=d.path,
                primary_key=d.primary_key, temporal_column=d.temporal_column,
                grain=d.grain, arrival_lag_days=d.arrival_lag_days,
                references=d.references or {}, n_rows=d.n_rows,
                columns=d.columns,
            )
        # Point dataset_path at the FACT table so legacy code-paths still work.
        fact = next((d for d in reg.datasets if d.role == "fact"), None)
        if fact:
            p = Path(fact.path)
            if not p.is_absolute():
                # try repo-root → registry-dir → project-root
                from pathlib import Path as _P
                repo_root = _P(__file__).resolve().parents[2]
                reg_dir = _P(self.config.registry_path).resolve().parent
                for cand in [repo_root / fact.path,
                             reg_dir / fact.path,
                             reg_dir.parent / fact.path,
                             self.root / fact.path]:
                    if cand.exists():
                        p = cand
                        break
            self.config.dataset_path = str(p.resolve())
        # Persist updated config (dataset_path resolved) to the ledger.
        import json as _json
        self.ledger.update_run(self.run_id,
                               config_json=_json.dumps(self.config.model_dump(mode="json")))
        self._store_state({
            "registry_loaded": True,
            "n_datasets": len(reg.datasets),
            "ontology": reg.ontology,
        })
        self.trace.write("phase_transition", "orchestrator",
                         {"phase": "register", "n_datasets": len(reg.datasets),
                          "roles": sorted({d.role for d in reg.datasets})})
        return PhaseOutput(Phase.REGISTER,
                           f"registered {len(reg.datasets)} datasets", 0, 0.0)

    # ------------------------------------------------------- phase: kg_build
    def phase_kg_build(self) -> PhaseOutput:
        self.state.set_phase(Phase.KG_BUILD)
        if not self.config.registry_path:
            return PhaseOutput(Phase.KG_BUILD, "skipped (no registry)", 0, 0.0)
        reg = Registry.from_yaml(Path(self.config.registry_path))
        # Use ledger-cached datasets so we don't re-read files
        for ds in reg.datasets:
            row = next((r for r in self.ledger.list_datasets(self.run_id)
                        if r["name"] == ds.name), None)
            if row:
                ds.n_rows = row["n_rows"]
                ds.columns = row["columns"]
        ont = Ontology.load(self.config.ontology or reg.ontology)
        g = build_graph(reg, ont)
        persist_graph(g, self.ledger, self.run_id)
        from ..kg import graph_summary
        summary = graph_summary(g)
        self._store_state({"kg_summary": summary})
        self.trace.write("phase_transition", "orchestrator",
                         {"phase": "kg_build", **summary})
        return PhaseOutput(Phase.KG_BUILD,
                           f"graph: {summary['total_nodes']} nodes, "
                           f"{summary['total_edges']} edges", 0, 0.0)

    # -------------------------------------------------------- phase: profile
    def phase_profile(self) -> PhaseOutput:
        self.state.set_phase(Phase.PROFILE)
        if not self.config.dataset_path:
            return PhaseOutput(Phase.PROFILE, "skipped (no dataset_path)", 0, 0.0)
        agent = ProfilerAgent()
        result = agent.run(self._ctx())
        self.ledger.add_finding(
            self.run_id, "profiler", "summary",
            result.final_text[:8000] or "(no summary)",
        )
        self._store_state({"profile_summary": result.final_text})
        return self._phase_output(Phase.PROFILE, result)

    # ----------------------------------------------------- phase: understand
    def phase_understand(self) -> PhaseOutput:
        self.state.set_phase(Phase.UNDERSTAND)
        agent = UnderstanderAgent()
        result = agent.run(self._ctx())
        self.ledger.add_finding(self.run_id, "understander", "summary",
                                result.final_text[:8000])
        self._store_state({"understand_summary": result.final_text})
        return self._phase_output(Phase.UNDERSTAND, result)

    # --------------------------------------------------- phase: hypothesise
    def phase_hypothesise(self) -> PhaseOutput:
        self.state.set_phase(Phase.HYPOTHESISE)
        agent = HypothesiserAgent()
        result = agent.run(self._ctx())
        self.ledger.add_finding(self.run_id, "hypothesiser", "summary",
                                result.final_text[:8000])
        self._store_state({"hypothesise_summary": result.final_text})
        return self._phase_output(Phase.HYPOTHESISE, result)

    # ----------------------------------------------------- phase: decompose
    def phase_decompose(self) -> PhaseOutput:
        self.state.set_phase(Phase.DECOMPOSE)
        agent = DecomposerAgent()
        result = agent.run(self._ctx())
        self.ledger.add_finding(self.run_id, "decomposer", "summary",
                                result.final_text[:8000])
        self._store_state({"decompose_summary": result.final_text})
        return self._phase_output(Phase.DECOMPOSE, result)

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
        # Prefer sub-hypothesis plan if present (new flow); fall back to plan_text
        sub_hyps = self.ledger.list_sub_hypotheses(self.run_id)
        if sub_hyps:
            lines = ["## Sub-hypotheses to implement features for"]
            for sh in sub_hyps:
                lines.append(f"- **{sh['title']}** (sub_hypothesis_id={sh['id']})")
                lines.append(f"  claim: {sh['claim']}")
                lines.append(f"  feature_families: {', '.join(sh['feature_families'])}")
            plan_text = "\n".join(lines)
        else:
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
