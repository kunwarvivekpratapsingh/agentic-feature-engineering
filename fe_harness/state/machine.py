"""Phase state machine with approval checkpoints."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from ..memory import FeatureLedger


class Phase(str, Enum):
    INIT = "init"
    REGISTER = "register"
    KG_BUILD = "kg_build"
    PROFILE = "profile"
    UNDERSTAND = "understand"
    HYPOTHESISE = "hypothesise"
    DECOMPOSE = "decompose"
    PLAN = "plan"
    GENERATE = "generate"
    CRITIQUE = "critique"
    RANK = "rank"
    REPORT = "report"
    DONE = "done"


ORDER: list[Phase] = [
    Phase.INIT, Phase.REGISTER, Phase.KG_BUILD, Phase.PROFILE,
    Phase.UNDERSTAND, Phase.HYPOTHESISE, Phase.DECOMPOSE,
    Phase.PLAN, Phase.GENERATE, Phase.CRITIQUE, Phase.RANK,
    Phase.REPORT, Phase.DONE,
]

# Human-in-the-loop checkpoints occur AFTER these phases complete.
APPROVAL_AFTER: set[Phase] = {
    Phase.UNDERSTAND, Phase.HYPOTHESISE, Phase.CRITIQUE,
}


class StateMachine:
    def __init__(self, ledger: FeatureLedger, run_id: str):
        self.ledger = ledger
        self.run_id = run_id

    @property
    def current(self) -> Phase:
        run = self.ledger.get_run(self.run_id)
        if not run:
            raise RuntimeError(f"Run {self.run_id} not found")
        return Phase(run.phase)

    def set_phase(self, phase: Phase) -> None:
        self.ledger.update_run(self.run_id, phase=phase.value)

    def advance(self) -> Phase:
        cur = self.current
        idx = ORDER.index(cur)
        if idx == len(ORDER) - 1:
            return cur
        nxt = ORDER[idx + 1]
        self.set_phase(nxt)
        return nxt

    def needs_approval(self, phase: Optional[Phase] = None) -> bool:
        return (phase or self.current) in APPROVAL_AFTER

    @staticmethod
    def all_phases() -> list[Phase]:
        return list(ORDER)
