"""JSONL trace writer + reader."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TraceEvent:
    ts: str
    run_id: str
    turn: int
    agent: str
    event_type: str        # agent_start | agent_message | tool_call | tool_result
                           # | usage | approval | phase_transition | error
    payload: dict = field(default_factory=dict)
    prompt_hash: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


class TraceWriter:
    def __init__(self, path: Path, run_id: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self._turn = 0

    def next_turn(self) -> int:
        self._turn += 1
        return self._turn

    def write(self, event_type: str, agent: str, payload: dict, **kw: Any) -> None:
        evt = TraceEvent(
            ts=_now_iso(),
            run_id=self.run_id,
            turn=self._turn,
            agent=agent,
            event_type=event_type,
            payload=payload,
            **kw,
        )
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(evt), default=str) + "\n")

    @staticmethod
    def hash_prompt(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def read(path: Path) -> list[dict]:
        p = Path(path)
        if not p.exists():
            return []
        out = []
        with p.open() as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out


class StopWatch:
    """Simple millisecond stopwatch used inside the LLM client."""

    def __enter__(self) -> "StopWatch":
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.ms = int((time.perf_counter() - self._t0) * 1000)
