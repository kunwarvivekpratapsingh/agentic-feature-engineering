"""SQLite-backed memory: runs, features, approvals, findings."""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from .schema import SCHEMA_SQL


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uid(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


@dataclass
class RunRecord:
    id: str
    created_at: str
    updated_at: str
    phase: str
    status: str
    config_json: str
    state_json: str = "{}"
    total_tokens: int = 0
    total_cost_usd: float = 0.0


@dataclass
class FeatureRecord:
    id: str
    run_id: str
    name: str
    family: str
    status: str
    description: str
    rationale: Optional[str] = None
    code: Optional[str] = None
    artifact_path: Optional[str] = None
    dtype: Optional[str] = None
    score_json: str = "{}"
    rank: Optional[int] = None
    created_at: str = field(default_factory=_now)
    updated_at: str = field(default_factory=_now)


@dataclass
class ApprovalRecord:
    id: str
    run_id: str
    phase: str
    prompt: str
    decision: Optional[str] = None
    user_input: Optional[str] = None
    created_at: str = field(default_factory=_now)
    resolved_at: Optional[str] = None


class FeatureLedger:
    """SQLite-backed ledger for the harness."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA_SQL)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ---------- Runs ----------
    def create_run(self, config: dict) -> RunRecord:
        rid = _uid("run_")
        now = _now()
        rec = RunRecord(
            id=rid,
            created_at=now,
            updated_at=now,
            phase="init",
            status="active",
            config_json=json.dumps(config),
        )
        with self._conn() as c:
            c.execute(
                """INSERT INTO runs (id, created_at, updated_at, phase, status,
                   config_json, state_json, total_tokens, total_cost_usd)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (rec.id, rec.created_at, rec.updated_at, rec.phase, rec.status,
                 rec.config_json, rec.state_json, rec.total_tokens, rec.total_cost_usd),
            )
        return rec

    def get_run(self, run_id: str) -> Optional[RunRecord]:
        with self._conn() as c:
            row = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        return RunRecord(**dict(row)) if row else None

    def latest_run(self) -> Optional[RunRecord]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        return RunRecord(**dict(row)) if row else None

    def list_runs(self) -> list[RunRecord]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
        return [RunRecord(**dict(r)) for r in rows]

    def update_run(self, run_id: str, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = _now()
        cols = ", ".join(f"{k}=?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE runs SET {cols} WHERE id=?",
                      (*fields.values(), run_id))

    def add_tokens_cost(self, run_id: str, tokens: int, cost_usd: float) -> None:
        with self._conn() as c:
            c.execute(
                """UPDATE runs SET total_tokens = total_tokens + ?,
                   total_cost_usd = total_cost_usd + ?, updated_at=?
                   WHERE id=?""",
                (tokens, cost_usd, _now(), run_id),
            )

    # ---------- Features ----------
    def add_feature(self, run_id: str, name: str, family: str, description: str,
                    rationale: str = "", code: str = "", status: str = "proposed",
                    artifact_path: Optional[str] = None,
                    dtype: Optional[str] = None) -> FeatureRecord:
        rec = FeatureRecord(
            id=_uid("ft_"),
            run_id=run_id,
            name=name,
            family=family,
            status=status,
            description=description,
            rationale=rationale,
            code=code,
            artifact_path=artifact_path,
            dtype=dtype,
        )
        with self._conn() as c:
            c.execute(
                """INSERT INTO features (id, run_id, name, family, status, description,
                   rationale, code, artifact_path, dtype, score_json, rank,
                   created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (rec.id, rec.run_id, rec.name, rec.family, rec.status, rec.description,
                 rec.rationale, rec.code, rec.artifact_path, rec.dtype, rec.score_json,
                 rec.rank, rec.created_at, rec.updated_at),
            )
        return rec

    def update_feature(self, feature_id: str, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = _now()
        cols = ", ".join(f"{k}=?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE features SET {cols} WHERE id=?",
                      (*fields.values(), feature_id))

    def list_features(self, run_id: str,
                      status: Optional[str] = None) -> list[FeatureRecord]:
        q = "SELECT * FROM features WHERE run_id=?"
        params: tuple = (run_id,)
        if status:
            q += " AND status=?"
            params = (run_id, status)
        q += " ORDER BY rank IS NULL, rank ASC, created_at ASC"
        with self._conn() as c:
            rows = c.execute(q, params).fetchall()
        return [FeatureRecord(**dict(r)) for r in rows]

    def get_feature_by_name(self, run_id: str,
                            name: str) -> Optional[FeatureRecord]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM features WHERE run_id=? AND name=?",
                (run_id, name),
            ).fetchone()
        return FeatureRecord(**dict(row)) if row else None

    # ---------- Approvals ----------
    def create_approval(self, run_id: str, phase: str,
                        prompt: str) -> ApprovalRecord:
        rec = ApprovalRecord(
            id=_uid("ap_"), run_id=run_id, phase=phase, prompt=prompt,
            decision="pending",
        )
        with self._conn() as c:
            c.execute(
                """INSERT INTO approvals (id, run_id, phase, prompt, decision,
                   user_input, created_at, resolved_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (rec.id, rec.run_id, rec.phase, rec.prompt, rec.decision,
                 rec.user_input, rec.created_at, rec.resolved_at),
            )
        return rec

    def resolve_approval(self, approval_id: str, decision: str,
                         user_input: str = "") -> None:
        with self._conn() as c:
            c.execute(
                """UPDATE approvals SET decision=?, user_input=?, resolved_at=?
                   WHERE id=?""",
                (decision, user_input, _now(), approval_id),
            )

    def pending_approvals(self, run_id: str) -> list[ApprovalRecord]:
        with self._conn() as c:
            rows = c.execute(
                """SELECT * FROM approvals WHERE run_id=? AND decision='pending'
                   ORDER BY created_at""",
                (run_id,),
            ).fetchall()
        return [ApprovalRecord(**dict(r)) for r in rows]

    # ---------- Findings ----------
    def add_finding(self, run_id: str, agent: str, category: str,
                    body: str) -> None:
        with self._conn() as c:
            c.execute(
                """INSERT INTO findings (run_id, agent, category, body, created_at)
                   VALUES (?,?,?,?,?)""",
                (run_id, agent, category, body, _now()),
            )

    def list_findings(self, run_id: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM findings WHERE run_id=? ORDER BY created_at",
                (run_id,),
            ).fetchall()
        return [dict(r) for r in rows]
