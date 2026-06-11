"""Backend additions: create + launch + stream fe-harness runs from the UI.

This module exposes a small `live_router` (mounted on /api by server.py) that:
  - Lists pre-built templates the UI can pick from
  - Creates new `.fe/` projects from one of three sources:
      • a bundled template registry (e.g. payments)
      • a CSV upload (single-table mode)
      • a user-supplied "custom project path" (their own registry.yaml +
        ontology.yaml + data files — the workplace flow)
  - Launches the full pipeline as a background asyncio task
  - Streams trace events (phase transitions, agent messages, tool calls,
    features) via Server-Sent Events.

The CLI remains the source of truth — these endpoints reuse the exact same
`Orchestrator` and `FeatureLedger`, so a run started from the UI is
indistinguishable from one started by `fe run`.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import yaml
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from fe_harness.agents.orchestrator import Orchestrator
from fe_harness.config import (
    CVStrategy,
    FEConfig,
    PROJECT_DIR_NAME,
    TaskType,
    ensure_project_dir,
)
from fe_harness.memory import FeatureLedger
from fe_harness.state import Phase


# Workspaces created from the UI live here so they survive a backend restart
# but are obviously segregated from the bundled `examples/` and `demo*/`.
WORKSPACE_ROOT = Path("/app/workspaces")
WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)


# Project roots created via the UI are tracked in memory so `_project_roots`
# in server.py can pick them up. server.py imports `extra_roots()` from here.
_EXTRA_ROOTS: list[Path] = []


def _bootstrap_workspaces() -> None:
    """Discover any `.fe/` projects under WORKSPACE_ROOT on import so
    UI-created runs survive a backend restart."""
    if not WORKSPACE_ROOT.exists():
        return
    for child in WORKSPACE_ROOT.iterdir():
        if child.is_dir() and (child / PROJECT_DIR_NAME).exists():
            if child not in _EXTRA_ROOTS:
                _EXTRA_ROOTS.append(child.resolve())


_bootstrap_workspaces()


def extra_roots() -> list[Path]:
    return list(_EXTRA_ROOTS)


def _add_root(p: Path) -> None:
    if p not in _EXTRA_ROOTS:
        _EXTRA_ROOTS.append(p)


# Track running pipeline tasks per run so we don't double-start.
_RUNNING: dict[str, asyncio.Task] = {}


# Track live status events per run (for SSE)
_STATUS: dict[str, list[dict]] = {}


def _push_status(run_id: str, event: dict) -> None:
    _STATUS.setdefault(run_id, []).append(
        {**event, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    )


# ------------------------------------------------------------------ schemas

class TemplateInfo(BaseModel):
    id: str
    name: str
    description: str
    registry_path: str
    ontology: str


class CreateRunRequest(BaseModel):
    mode: str                          # "demo" | "csv" | "custom"
    problem_statement: str
    name: Optional[str] = None         # human label for the workspace
    template_id: Optional[str] = None  # used when mode="demo"
    csv_path: Optional[str] = None     # used when mode="csv"
    target_column: Optional[str] = None
    time_column: Optional[str] = None
    task_type: str = "classification"
    cv_strategy: str = "kfold"
    custom_root: Optional[str] = None  # used when mode="custom"
    model: str = "gpt-5.2"


class CreateRunResponse(BaseModel):
    root: str
    run_id: str
    mode: str


# ------------------------------------------------------------------ templates

TEMPLATES: list[TemplateInfo] = [
    TemplateInfo(
        id="payments",
        name="Payments — Fraud detection (multi-table)",
        description=(
            "Synthetic card-not-present payments dataset with auth, fraud labels, "
            "clearing, settlement, chargebacks, merchants, and devices. Demonstrates "
            "the knowledge-graph driven multi-table pipeline."
        ),
        registry_path=str(Path("/app/examples/payments/registry.yaml").resolve()),
        ontology="payments",
    ),
]


# ------------------------------------------------------------------ helpers

def _slug(name: str) -> str:
    out = "".join(c if c.isalnum() or c in "-_" else "-" for c in (name or "").strip())
    return out[:40] or "run"


def _new_workspace(label: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    p = WORKSPACE_ROOT / f"{stamp}-{_slug(label) or 'workspace'}"
    p.mkdir(parents=True, exist_ok=True)
    ensure_project_dir(p)
    return p


def _resolve_template(tid: str) -> TemplateInfo:
    for t in TEMPLATES:
        if t.id == tid:
            return t
    raise HTTPException(404, f"template '{tid}' not found")


# ------------------------------------------------------------------ router

live = APIRouter(prefix="/api")


@live.get("/templates")
def list_templates() -> dict:
    return {"templates": [t.model_dump() for t in TEMPLATES]}


@live.post("/uploads/csv")
async def upload_csv(file: UploadFile = File(...)) -> dict:
    """Stash an uploaded CSV in a fresh staging dir, return its absolute path."""
    if not file.filename.lower().endswith((".csv", ".parquet")):
        raise HTTPException(400, "only .csv / .parquet uploads allowed")
    stage = WORKSPACE_ROOT / "_uploads" / uuid.uuid4().hex[:10]
    stage.mkdir(parents=True, exist_ok=True)
    out = stage / file.filename
    with out.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    return {"path": str(out.resolve()), "size_bytes": out.stat().st_size}


@live.post("/runs/new", response_model=CreateRunResponse)
def create_run(req: CreateRunRequest) -> CreateRunResponse:
    """Create a project + register a fresh run. Does NOT launch the pipeline."""
    if req.mode == "custom":
        if not req.custom_root:
            raise HTTPException(400, "custom_root is required when mode=custom")
        root = Path(req.custom_root).expanduser().resolve()
        if not root.exists():
            raise HTTPException(404, f"custom_root not found: {root}")
        # Find a registry.yaml at the root (or root/registry.yaml).
        reg = root / "registry.yaml"
        if not reg.exists():
            # Allow a registry directly named in custom_root
            if root.suffix in {".yaml", ".yml"} and root.exists():
                reg = root
                root = root.parent
            else:
                raise HTTPException(
                    400,
                    f"no registry.yaml found at {root}. Place your registry.yaml and "
                    f"ontology.yaml + knowledge tables here.",
                )
        ensure_project_dir(root)
        cfg = _config_for_registry(reg, problem=req.problem_statement, model=req.model)

    elif req.mode == "demo":
        tpl = _resolve_template(req.template_id or "payments")
        # Copy the run into a fresh workspace so it's isolated and the bundled
        # `examples/` stays clean. We do NOT copy parquet data (size); we
        # reference it in-place via absolute paths in the registry.
        root = _new_workspace(req.name or tpl.id)
        reg_src = Path(tpl.registry_path)
        # Rewrite paths in the copy so they're absolute (registry uses relative
        # paths from repo root by default).
        reg_dst = root / "registry.yaml"
        _absolutise_registry(reg_src, reg_dst)
        cfg = _config_for_registry(reg_dst,
                                   problem=req.problem_statement or _read_problem(reg_src),
                                   model=req.model,
                                   ontology=tpl.ontology)

    elif req.mode == "csv":
        if not req.csv_path or not req.target_column:
            raise HTTPException(400, "csv_path and target_column required")
        csv_p = Path(req.csv_path).expanduser().resolve()
        if not csv_p.exists():
            raise HTTPException(404, f"csv not found: {csv_p}")
        root = _new_workspace(req.name or csv_p.stem)
        cfg = FEConfig(
            dataset_path=str(csv_p),
            target_column=req.target_column,
            task_type=TaskType(req.task_type),
            cv_strategy=CVStrategy(req.cv_strategy),
            time_column=req.time_column,
            problem_statement=req.problem_statement,
            model=req.model,
        )
    else:
        raise HTTPException(400, f"unknown mode '{req.mode}'")

    cfg.save(root)
    led = FeatureLedger(root / PROJECT_DIR_NAME / "ledger.sqlite")
    run = led.create_run(cfg.model_dump(mode="json"))
    _add_root(root)
    _push_status(run.id, {"event": "created", "phase": "init", "root": str(root)})
    return CreateRunResponse(root=str(root), run_id=run.id, mode=req.mode)


def _read_problem(reg_path: Path) -> str:
    try:
        data = yaml.safe_load(reg_path.read_text()) or {}
        return data.get("problem_statement", "") or ""
    except Exception:
        return ""


def _absolutise_registry(src: Path, dst: Path) -> None:
    """Copy `src` to `dst`, rewriting every dataset path to absolute."""
    data = yaml.safe_load(src.read_text()) or {}
    repo_root = src.resolve().parents[2]  # /app/examples/payments/registry.yaml -> /app
    for d in data.get("datasets", []):
        p = Path(d["path"])
        if not p.is_absolute():
            d["path"] = str((repo_root / p).resolve())
    dst.write_text(yaml.safe_dump(data, sort_keys=False))


def _config_for_registry(reg_path: Path, *, problem: str, model: str,
                         ontology: Optional[str] = None) -> FEConfig:
    data = yaml.safe_load(reg_path.read_text()) or {}
    ont = ontology or data.get("ontology", "default")
    return FEConfig(
        registry_path=str(reg_path.resolve()),
        ontology=ont,
        problem_statement=problem or data.get("problem_statement", "") or None,
        model=model,
    )


# --------------------------------------------------------------- launch

# Phase sequences (must mirror Orchestrator.run_cmd in cli.py).
_MULTI_SEQ = [
    "phase_register", "phase_kg_build", "phase_understand",
    "phase_hypothesise", "phase_decompose", "phase_generate",
    "phase_critique", "phase_rank", "phase_report",
]
_SINGLE_SEQ = [
    "phase_profile", "phase_plan", "phase_generate",
    "phase_critique", "phase_rank", "phase_report",
]


async def _run_pipeline(root: Path, run_id: str) -> None:
    """Background task — drives the full pipeline, pushing live status."""
    _push_status(run_id, {"event": "pipeline_started", "phase": "init"})
    try:
        # `Orchestrator` is sync + heavy → run each phase in a thread.
        orch = await asyncio.to_thread(Orchestrator, root, run_id)
        seq = _MULTI_SEQ if orch.config.registry_path else _SINGLE_SEQ
        for phase_name in seq:
            _push_status(run_id, {"event": "phase_start", "phase": phase_name.replace("phase_", "")})
            fn = getattr(orch, phase_name)
            out = await asyncio.to_thread(fn)
            _push_status(run_id, {
                "event": "phase_done",
                "phase": out.phase.value,
                "tokens": out.usage_tokens,
                "cost_usd": round(out.cost_usd, 6),
            })
        _push_status(run_id, {"event": "pipeline_complete", "phase": "done"})
    except Exception as exc:                                        # noqa: BLE001
        _push_status(run_id, {"event": "error",
                              "error": f"{type(exc).__name__}: {exc}"})
        # Mark the run failed in the ledger so the UI reflects it.
        try:
            led = FeatureLedger(root / PROJECT_DIR_NAME / "ledger.sqlite")
            led.update_run(run_id, status="failed")
        except Exception:
            pass
    finally:
        _RUNNING.pop(run_id, None)


@live.post("/runs/{run_id}/start")
async def start_pipeline(run_id: str, root: Optional[str] = Query(None)) -> dict:
    if not root:
        raise HTTPException(400, "root query param required (returned by /runs/new)")
    rp = Path(root).expanduser().resolve()
    if not (rp / PROJECT_DIR_NAME).exists():
        raise HTTPException(404, f"no .fe at {rp}")
    if run_id in _RUNNING:
        return {"ok": True, "already_running": True}
    task = asyncio.create_task(_run_pipeline(rp, run_id))
    _RUNNING[run_id] = task
    return {"ok": True, "started": True}


@live.get("/runs/{run_id}/events")
async def stream_events(run_id: str, root: Optional[str] = Query(None)):
    """Server-Sent Events stream of trace + status for a run.

    Yields:
      - every status push (`event: status`, data: JSON)
      - every NEW trace line written to `.fe/traces/{run_id}.jsonl`
        (`event: trace`, data: JSON)
      - a heartbeat every 15s so proxies don't close the connection
    """
    rp = Path(root).expanduser().resolve() if root else None
    if rp is None or not (rp / PROJECT_DIR_NAME).exists():
        raise HTTPException(404, f"no .fe at {rp}")
    trace_path = rp / PROJECT_DIR_NAME / "traces" / f"{run_id}.jsonl"

    async def gen():
        seen_status = 0
        seen_bytes = 0
        last_heartbeat = time.time()
        # Replay everything we've already buffered so a late subscriber catches up.
        buffered = list(_STATUS.get(run_id, []))
        for s in buffered:
            yield _sse("status", s)
        seen_status = len(buffered)
        if trace_path.exists():
            data = trace_path.read_bytes()
            seen_bytes = len(data)
            for line in data.decode("utf-8", errors="ignore").splitlines():
                if line.strip():
                    yield _sse("trace", json.loads(line))

        while True:
            await asyncio.sleep(0.5)
            # Drain new status
            allst = _STATUS.get(run_id, [])
            while seen_status < len(allst):
                yield _sse("status", allst[seen_status])
                seen_status += 1
            # Tail new trace lines
            if trace_path.exists():
                size = trace_path.stat().st_size
                if size > seen_bytes:
                    with trace_path.open("rb") as f:
                        f.seek(seen_bytes)
                        chunk = f.read().decode("utf-8", errors="ignore")
                    seen_bytes = size
                    for line in chunk.splitlines():
                        if line.strip():
                            try:
                                yield _sse("trace", json.loads(line))
                            except Exception:
                                pass

            now = time.time()
            if now - last_heartbeat > 15:
                yield ": heartbeat\n\n"
                last_heartbeat = now

            # Auto-close when pipeline is done AND we have no buffered work
            if run_id not in _RUNNING:
                allst = _STATUS.get(run_id, [])
                if allst and allst[-1].get("event") in {"pipeline_complete", "error"}:
                    # give the client a final flush
                    await asyncio.sleep(0.5)
                    yield _sse("status", {"event": "stream_close"})
                    return

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",     # disable nginx buffering
        },
    )


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
