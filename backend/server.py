"""Read-only viewer API for the fe-harness.

Exposes runs, features, traces, findings, approvals, and reports from any
`.fe/` project directory. The CLI harness is the source of truth — this
server only reads from its SQLite ledger + JSONL traces + report files.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
from pathlib import Path
from typing import Optional

import markdown as md_lib
from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Query
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")
# Also load the repo-root .env (where EMERGENT_LLM_KEY etc. live)
load_dotenv(ROOT_DIR.parent / ".env", override=False)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("fe-viewer")


# --------------------------------------------------------------------- helpers
def _project_roots() -> list[Path]:
    """Discover `.fe/` project directories.

    Order: live-created workspaces (UI) → FE_PROJECT_ROOTS (CSV) →
    FE_PROJECT_ROOT → none.
    """
    csv = os.environ.get("FE_PROJECT_ROOTS", "")
    singletons = os.environ.get("FE_PROJECT_ROOT", "")
    candidates: list[Path] = []
    # Lazy import so this file stays importable in isolation (e.g. tests).
    try:
        from live_runs import extra_roots as _extra
        candidates.extend(_extra())
    except Exception:
        pass
    for token in (csv.split(",") if csv else []) + [singletons]:
        t = token.strip()
        if not t:
            continue
        p = Path(t).expanduser()
        if (p / ".fe").exists():
            candidates.append(p.resolve())
    # de-dup, preserve order
    seen: set[str] = set()
    out: list[Path] = []
    for c in candidates:
        if str(c) not in seen:
            seen.add(str(c))
            out.append(c)
    return out


def _resolve_root(root_param: Optional[str]) -> Path:
    roots = _project_roots()
    if root_param:
        p = Path(root_param).expanduser().resolve()
        if not (p / ".fe").exists():
            raise HTTPException(404, f"No `.fe/` directory at {p}")
        return p
    if not roots:
        raise HTTPException(
            404,
            "No fe-harness project found. Set FE_PROJECT_ROOT or pass ?root=PATH.",
        )
    return roots[0]


def _ledger(root: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(root / ".fe" / "ledger.sqlite")
    conn.row_factory = sqlite3.Row
    return conn


def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


# --------------------------------------------------------------------- schemas
class ApprovalDecision(BaseModel):
    decision: str  # approve | reject | edit
    user_input: str = ""


# ----------------------------------------------------------------------- app
app = FastAPI(title="fe-harness viewer")
api = APIRouter(prefix="/api")


@api.get("/")
def root_check():
    return {"service": "fe-harness-viewer", "ok": True}


@api.get("/projects")
def list_projects():
    roots = _project_roots()
    return {
        "projects": [
            {
                "root": str(p),
                "name": p.name,
                "config": _read_config(p),
                "n_runs": _count_runs(p),
            }
            for p in roots
        ],
    }


def _read_config(root: Path) -> dict:
    cfg_path = root / ".fe" / "config.yaml"
    if not cfg_path.exists():
        return {}
    try:
        import yaml
        return yaml.safe_load(cfg_path.read_text()) or {}
    except Exception:
        return {}


def _count_runs(root: Path) -> int:
    try:
        with _ledger(root) as conn:
            return conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    except Exception:
        return 0


# ---------------------------------------------------------------------- runs
@api.get("/runs")
def list_runs(root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        runs = _rows(c, "SELECT id, created_at, updated_at, phase, status, "
                        "total_tokens, total_cost_usd FROM runs "
                        "ORDER BY created_at DESC")
    return {"root": str(r), "runs": runs}


@api.get("/runs/{run_id}")
def get_run(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        row = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if not row:
        raise HTTPException(404, f"run {run_id} not found")
    rec = dict(row)
    rec["config"] = _safe_json(rec.pop("config_json", "{}"))
    rec["state"] = _safe_json(rec.pop("state_json", "{}"))
    rec["counts"] = _run_counts(r, run_id)
    return rec


def _run_counts(root: Path, run_id: str) -> dict:
    with _ledger(root) as c:
        n_feat = c.execute("SELECT COUNT(*) FROM features WHERE run_id=?",
                           (run_id,)).fetchone()[0]
        n_impl = c.execute(
            "SELECT COUNT(*) FROM features WHERE run_id=? AND status='implemented'",
            (run_id,)).fetchone()[0]
        n_ranked = c.execute(
            "SELECT COUNT(*) FROM features WHERE run_id=? AND status='ranked'",
            (run_id,)).fetchone()[0]
        n_rejected = c.execute(
            "SELECT COUNT(*) FROM features WHERE run_id=? AND status='rejected'",
            (run_id,)).fetchone()[0]
        n_pending = c.execute(
            "SELECT COUNT(*) FROM approvals WHERE run_id=? AND decision='pending'",
            (run_id,)).fetchone()[0]
        n_find = c.execute("SELECT COUNT(*) FROM findings WHERE run_id=?",
                           (run_id,)).fetchone()[0]
    return {"features": n_feat, "implemented": n_impl, "ranked": n_ranked,
            "rejected": n_rejected, "pending_approvals": n_pending,
            "findings": n_find}


@api.get("/runs/{run_id}/features")
def list_features(run_id: str, root: Optional[str] = Query(None),
                  status: Optional[str] = Query(None)):
    r = _resolve_root(root)
    q = "SELECT * FROM features WHERE run_id=?"
    params: tuple = (run_id,)
    if status:
        q += " AND status=?"
        params = (run_id, status)
    q += " ORDER BY rank IS NULL, rank ASC, created_at ASC"
    with _ledger(r) as c:
        rows = _rows(c, q, params)
    for row in rows:
        row["scores"] = _safe_json(row.pop("score_json", "{}"))
    return {"count": len(rows), "features": rows}


@api.get("/runs/{run_id}/findings")
def list_findings(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        rows = _rows(c,
                     "SELECT * FROM findings WHERE run_id=? ORDER BY created_at",
                     (run_id,))
    return {"count": len(rows), "findings": rows}


@api.get("/runs/{run_id}/approvals")
def list_approvals(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        rows = _rows(c,
                     "SELECT * FROM approvals WHERE run_id=? ORDER BY created_at",
                     (run_id,))
    return {"count": len(rows), "approvals": rows}


@api.post("/runs/{run_id}/approvals/{approval_id}")
def resolve_approval(run_id: str, approval_id: str,
                     body: ApprovalDecision,
                     root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    if body.decision not in {"approve", "reject", "edit"}:
        raise HTTPException(400, "decision must be approve|reject|edit")
    with _ledger(r) as c:
        ap = c.execute("SELECT * FROM approvals WHERE id=? AND run_id=?",
                       (approval_id, run_id)).fetchone()
        if not ap:
            raise HTTPException(404, "approval not found")
        from datetime import datetime, timezone
        c.execute("UPDATE approvals SET decision=?, user_input=?, "
                  "resolved_at=? WHERE id=?",
                  (body.decision, body.user_input,
                   datetime.now(timezone.utc).isoformat(), approval_id))
        c.commit()
    return {"ok": True, "approval_id": approval_id, "decision": body.decision}


@api.get("/runs/{run_id}/trace")
def get_trace(run_id: str, root: Optional[str] = Query(None),
              tail: int = Query(200, ge=1, le=5000)):
    r = _resolve_root(root)
    path = r / ".fe" / "traces" / f"{run_id}.jsonl"
    if not path.exists():
        return {"events": []}
    events: list[dict] = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(_sanitize(json.loads(line)))
            except Exception:
                continue
    totals = {
        "input_tokens": sum(int(e.get("input_tokens") or 0) for e in events),
        "output_tokens": sum(int(e.get("output_tokens") or 0) for e in events),
        "cost_usd": round(sum(float(e.get("cost_usd") or 0) for e in events), 6),
        "events": len(events),
    }
    return {"totals": totals, "events": events[-tail:]}


def _sanitize(obj):
    """Replace NaN/Inf floats with None so JSON serialisation never fails."""
    import math
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


@api.get("/runs/{run_id}/report")
def get_report(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    out_dir = r / ".fe" / "runs" / run_id
    md_path = out_dir / "report.md"
    json_path = out_dir / "report.json"
    if not md_path.exists():
        raise HTTPException(404, "report not generated yet — run `fe report`")
    md_text = md_path.read_text()
    html = md_lib.markdown(
        md_text,
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
    )
    payload = _safe_json(json_path.read_text()) if json_path.exists() else {}
    return {"markdown": md_text, "html": html, "json": payload}


@api.get("/runs/{run_id}/problem_space")
def get_problem_space(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        row = c.execute(
            "SELECT * FROM problem_spaces WHERE run_id=? ORDER BY created_at DESC LIMIT 1",
            (run_id,)).fetchone()
    if not row:
        return {"problem_space": None}
    d = dict(row)
    for k in ["entities_json", "forbidden_tables_json",
              "forbidden_columns_json", "evidence_json"]:
        d[k.replace("_json", "")] = _safe_json(d.pop(k))
    return {"problem_space": d}


@api.get("/runs/{run_id}/hypotheses")
def get_hypotheses(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        hyps = _rows(c, "SELECT * FROM hypotheses WHERE run_id=? ORDER BY created_at",
                     (run_id,))
        subs = _rows(c, "SELECT * FROM sub_hypotheses WHERE run_id=? ORDER BY created_at",
                     (run_id,))
        feats = _rows(c, "SELECT id, name, family, status, dtype, rank, "
                         "score_json, sub_hypothesis_id FROM features WHERE run_id=?",
                     (run_id,))
    for h in hyps:
        h["evidence"] = _safe_json(h.pop("evidence_json"))
    sub_index: dict = {}
    for s in subs:
        s["feature_families"] = _safe_json(s.pop("feature_families_json"))
        s["evidence"] = _safe_json(s.pop("evidence_json"))
        s["features"] = []
        sub_index[s["id"]] = s
    for f in feats:
        f["scores"] = _safe_json(f.pop("score_json"))
        sid = f.get("sub_hypothesis_id")
        if sid and sid in sub_index:
            sub_index[sid]["features"].append(f)
    hyp_index = {h["id"]: {**h, "sub_hypotheses": []} for h in hyps}
    for s in sub_index.values():
        if s["hypothesis_id"] in hyp_index:
            hyp_index[s["hypothesis_id"]]["sub_hypotheses"].append(s)
    return {"hypotheses": list(hyp_index.values()),
            "totals": {"hypotheses": len(hyps),
                       "sub_hypotheses": len(subs), "features": len(feats)}}


@api.get("/runs/{run_id}/datasets")
def get_datasets(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        rows = _rows(c, "SELECT * FROM datasets WHERE run_id=? ORDER BY role, name",
                     (run_id,))
    for d in rows:
        d["arrival_lag_days"] = _safe_json(d.pop("arrival_lag_days"))
        d["references"] = _safe_json(d.pop("references_json"))
        d["columns"] = _safe_json(d.pop("columns_json"))
    return {"datasets": rows, "count": len(rows)}


@api.get("/runs/{run_id}/kg")
def get_kg(run_id: str, root: Optional[str] = Query(None)):
    r = _resolve_root(root)
    with _ledger(r) as c:
        nodes = _rows(c, "SELECT * FROM kg_nodes WHERE run_id=?", (run_id,))
        edges = _rows(c, "SELECT * FROM kg_edges WHERE run_id=?", (run_id,))
    for n in nodes:
        n["props"] = _safe_json(n.pop("props_json"))
    for e in edges:
        e["props"] = _safe_json(e.pop("props_json"))
    node_kinds: dict = {}
    edge_kinds: dict = {}
    for n in nodes:
        node_kinds[n["kind"]] = node_kinds.get(n["kind"], 0) + 1
    for e in edges:
        edge_kinds[e["kind"]] = edge_kinds.get(e["kind"], 0) + 1
    return {"nodes": nodes, "edges": edges,
            "summary": {"node_kinds": node_kinds, "edge_kinds": edge_kinds,
                        "total_nodes": len(nodes), "total_edges": len(edges)}}


@api.get("/runs/{run_id}/export")
def export_features(run_id: str, root: Optional[str] = Query(None),
                    include_rejected: bool = Query(False)):
    """Return a stand-alone features.py module as plain text."""
    from fastapi.responses import PlainTextResponse
    import tempfile, json as _json
    from fe_harness.config import FEConfig
    from fe_harness.export import export_module
    from fe_harness.memory import FeatureLedger
    r = _resolve_root(root)
    led = FeatureLedger(r / ".fe" / "ledger.sqlite")
    run = led.get_run(run_id)
    if not run:
        raise HTTPException(404, f"run {run_id} not found")
    cfg = FEConfig(**_json.loads(run.config_json))
    with tempfile.NamedTemporaryFile("w+", suffix=".py", delete=False) as tmp:
        info = export_module(run_id=run_id, ledger=led, config=cfg,
                             out_path=Path(tmp.name),
                             include_rejected=include_rejected)
        text = Path(tmp.name).read_text()
    return PlainTextResponse(
        text,
        headers={
            "X-Feature-Count": str(info["n_features"]),
            "Content-Disposition": f'attachment; filename="features_{run_id}.py"',
        },
    )


def _safe_json(s):
    if isinstance(s, dict):
        return s
    try:
        return json.loads(s) if s else {}
    except Exception:
        return {}


# -----------------------------------------------------------------------------
from live_runs import live as _live_router  # noqa: E402

app.include_router(api)
app.include_router(_live_router)
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
