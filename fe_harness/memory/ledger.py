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

from .schema import SCHEMA_SQL, MIGRATIONS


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
    sub_hypothesis_id: Optional[str] = None
    family_role: Optional[str] = None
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
            for sql in MIGRATIONS:
                try:
                    c.execute(sql)
                except sqlite3.OperationalError:
                    pass  # column already exists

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


    # ---------- Datasets ----------
    def upsert_dataset(self, run_id: str, name: str, role: str, path: str,
                      primary_key: Optional[str], temporal_column: Optional[str],
                      grain: str, arrival_lag_days: Optional[list],
                      references: dict, n_rows: int, columns: list) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM datasets WHERE run_id=? AND name=?", (run_id, name))
            c.execute(
                """INSERT INTO datasets (run_id, name, role, path, primary_key,
                   temporal_column, grain, arrival_lag_days, references_json,
                   n_rows, columns_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (run_id, name, role, path, primary_key, temporal_column, grain,
                 json.dumps(arrival_lag_days), json.dumps(references),
                 int(n_rows), json.dumps(columns)),
            )

    def list_datasets(self, run_id: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM datasets WHERE run_id=? ORDER BY role, name",
                (run_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["arrival_lag_days"] = json.loads(d.pop("arrival_lag_days") or "null")
            d["references"] = json.loads(d.pop("references_json") or "{}")
            d["columns"] = json.loads(d.pop("columns_json") or "[]")
            out.append(d)
        return out

    # ---------- Problem Space ----------
    def create_problem_space(self, run_id: str, statement: str,
                             entities: list, decision: str,
                             outcome_metric: str, candidate_target: str,
                             temporal_origin: str, forbidden_tables: list,
                             forbidden_columns: list, evidence: dict) -> str:
        pid = _uid("ps_")
        with self._conn() as c:
            c.execute(
                """INSERT INTO problem_spaces
                   (id, run_id, statement, entities_json, decision, outcome_metric,
                    candidate_target, temporal_origin, forbidden_tables_json,
                    forbidden_columns_json, evidence_json, status, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (pid, run_id, statement, json.dumps(entities), decision,
                 outcome_metric, candidate_target, temporal_origin,
                 json.dumps(forbidden_tables), json.dumps(forbidden_columns),
                 json.dumps(evidence), "draft", _now()),
            )
        return pid

    def get_problem_space(self, run_id: str) -> Optional[dict]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM problem_spaces WHERE run_id=? ORDER BY created_at DESC LIMIT 1",
                (run_id,)).fetchone()
        if not row:
            return None
        d = dict(row)
        for k in ["entities_json", "forbidden_tables_json",
                  "forbidden_columns_json", "evidence_json"]:
            d[k.replace("_json", "")] = json.loads(d.pop(k) or "null")
        return d

    # ---------- Hypotheses ----------
    def add_hypothesis(self, run_id: str, problem_space_id: str,
                       title: str, statement: str, rationale: str,
                       evidence: dict) -> str:
        hid = _uid("hyp_")
        with self._conn() as c:
            c.execute(
                """INSERT INTO hypotheses
                   (id, run_id, problem_space_id, title, statement, rationale,
                    evidence_json, status, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (hid, run_id, problem_space_id, title, statement, rationale,
                 json.dumps(evidence), "proposed", _now()),
            )
        return hid

    def list_hypotheses(self, run_id: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM hypotheses WHERE run_id=? ORDER BY created_at",
                (run_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["evidence"] = json.loads(d.pop("evidence_json") or "{}")
            out.append(d)
        return out

    # ---------- Sub-hypotheses ----------
    def add_sub_hypothesis(self, run_id: str, hypothesis_id: str,
                           title: str, claim: str,
                           feature_families: list, evidence: dict) -> str:
        sid = _uid("sh_")
        with self._conn() as c:
            c.execute(
                """INSERT INTO sub_hypotheses
                   (id, run_id, hypothesis_id, title, claim,
                    feature_families_json, evidence_json, status, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (sid, run_id, hypothesis_id, title, claim,
                 json.dumps(feature_families), json.dumps(evidence),
                 "proposed", _now()),
            )
        return sid

    def list_sub_hypotheses(self, run_id: str,
                            hypothesis_id: Optional[str] = None) -> list[dict]:
        with self._conn() as c:
            if hypothesis_id:
                rows = c.execute(
                    """SELECT * FROM sub_hypotheses WHERE run_id=? AND hypothesis_id=?
                       ORDER BY created_at""",
                    (run_id, hypothesis_id)).fetchall()
            else:
                rows = c.execute(
                    "SELECT * FROM sub_hypotheses WHERE run_id=? ORDER BY created_at",
                    (run_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["feature_families"] = json.loads(d.pop("feature_families_json") or "[]")
            d["evidence"] = json.loads(d.pop("evidence_json") or "{}")
            out.append(d)
        return out
