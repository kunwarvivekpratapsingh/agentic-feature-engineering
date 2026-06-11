"""Built-in tool implementations exposed to agents.

All tools take a single dict of arguments and return a JSON-serializable dict.
"""
from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from ..config import FEConfig, project_dir
from ..memory import FeatureLedger
from ..sandbox import Sandbox
from ..trace import TraceWriter


_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")


class ToolContext:
    """Shared context handed to every tool handler."""

    def __init__(self, *, root: Path, config: FEConfig, run_id: str,
                 ledger: FeatureLedger, sandbox: Sandbox,
                 trace: TraceWriter, agent: str = "system"):
        self.root = Path(root)
        self.config = config
        self.run_id = run_id
        self.ledger = ledger
        self.sandbox = sandbox
        self.trace = trace
        self.agent = agent
        self.artifacts_dir = project_dir(self.root) / "artifacts" / run_id
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.features_dir = project_dir(self.root) / "features" / run_id
        self.features_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------- run_python
    def run_python(self, args: dict) -> dict:
        code = args.get("code", "")
        if not isinstance(code, str) or not code.strip():
            return {"error": "argument 'code' must be a non-empty string"}
        result = self.sandbox.run(
            code=code,
            dataset_path=Path(self.config.dataset_path),
            artifacts_dir=self.artifacts_dir,
        )
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "duration_s": result.duration_s,
            "timed_out": result.timed_out,
            "artifacts": [Path(p).name for p in result.artifacts],
            "mode": result.mode,
        }

    # ----------------------------------------------------------- read_dataset
    def read_dataset(self, args: dict) -> dict:
        n = int(args.get("rows", 5))
        n = max(1, min(n, 200))
        path = Path(self.config.dataset_path)
        try:
            if path.suffix in {".parquet", ".pq"}:
                df = pd.read_parquet(path)
            else:
                df = pd.read_csv(path)
        except Exception as e:
            return {"error": f"failed to read dataset: {e}"}
        head = df.head(n)
        return {
            "path": str(path),
            "shape": list(df.shape),
            "columns": [
                {"name": c, "dtype": str(df[c].dtype),
                 "n_unique": int(df[c].nunique(dropna=True)),
                 "n_missing": int(df[c].isna().sum())}
                for c in df.columns
            ],
            "head": head.to_dict(orient="records"),
            "target": self.config.target_column,
            "task_type": self.config.task_type.value,
            "time_column": self.config.time_column,
        }

    # ---------------------------------------------------------- write_feature
    def write_feature(self, args: dict) -> dict:
        name = args.get("name", "").strip()
        family = args.get("family", "other").strip() or "other"
        description = args.get("description", "").strip()
        rationale = args.get("rationale", "").strip()
        code = args.get("code", "").strip()
        if not _NAME_RE.match(name):
            return {"error": f"invalid feature name '{name}' (snake_case, <=64 chars)"}
        if not code:
            return {"error": "argument 'code' is required"}
        if self.ledger.get_feature_by_name(self.run_id, name):
            return {"error": f"feature '{name}' already exists"}

        # Persist code so the user can re-run / port it later.
        code_path = self.features_dir / f"{name}.py"
        code_path.write_text(_wrap_feature_code(name, code))

        # Execute it: contract is that the script writes
        # $OUTPUT_DIR/<name>.parquet with two columns: index + <name>.
        result = self.sandbox.run(
            code=code_path.read_text(),
            dataset_path=Path(self.config.dataset_path),
            artifacts_dir=self.artifacts_dir,
        )
        artifact = self.artifacts_dir / f"{name}.parquet"
        status = "implemented" if (result.returncode == 0 and artifact.exists()) else "rejected"

        dtype = None
        if artifact.exists():
            try:
                col = pd.read_parquet(artifact)
                dtype = str(col[name].dtype) if name in col.columns else None
            except Exception:
                pass

        rec = self.ledger.add_feature(
            run_id=self.run_id, name=name, family=family,
            description=description, rationale=rationale,
            code=code_path.read_text(), status=status,
            artifact_path=str(artifact) if artifact.exists() else None,
            dtype=dtype,
        )
        # Optional: bind to a sub-hypothesis if provided
        sh_id = (args.get("sub_hypothesis_id") or "").strip()
        family_role = (args.get("family_role") or "").strip()
        if sh_id or family_role:
            updates: dict = {}
            if sh_id:
                updates["sub_hypothesis_id"] = sh_id
            if family_role:
                updates["family_role"] = family_role
            self.ledger.update_feature(rec.id, **updates)
        return {
            "id": rec.id,
            "name": rec.name,
            "status": rec.status,
            "dtype": rec.dtype,
            "artifact": rec.artifact_path,
            "stdout": result.stdout[-2000:],
            "stderr": result.stderr[-2000:],
            "returncode": result.returncode,
        }

    # ----------------------------------------------------------- list_features
    def list_features(self, args: dict) -> dict:
        status = args.get("status")
        feats = self.ledger.list_features(self.run_id, status=status)
        return {
            "count": len(feats),
            "features": [
                {"id": f.id, "name": f.name, "family": f.family,
                 "status": f.status, "rank": f.rank,
                 "description": f.description,
                 "score": json.loads(f.score_json or "{}")}
                for f in feats
            ],
        }

    # -------------------------------------------------------------- query_state
    def query_state(self, args: dict) -> dict:
        run = self.ledger.get_run(self.run_id)
        feats = self.ledger.list_features(self.run_id)
        findings = self.ledger.list_findings(self.run_id)
        return {
            "phase": run.phase if run else "unknown",
            "status": run.status if run else "unknown",
            "n_features": len(feats),
            "n_implemented": sum(1 for f in feats if f.status == "implemented"),
            "n_rejected": sum(1 for f in feats if f.status == "rejected"),
            "total_tokens": run.total_tokens if run else 0,
            "total_cost_usd": round(run.total_cost_usd, 4) if run else 0,
            "recent_findings": findings[-10:],
        }

    # ---------------------------------------------------------- request_approval
    def request_approval(self, args: dict) -> dict:
        prompt = args.get("message", "Approval requested")
        phase = args.get("phase", "")
        rec = self.ledger.create_approval(self.run_id, phase, prompt)
        return {
            "approval_id": rec.id,
            "status": "pending",
            "message": "Approval recorded. Resolve with `fe approve` to continue.",
        }

    # ------------------------------------------------------------- log_finding
    def log_finding(self, args: dict) -> dict:
        category = args.get("category", "note")
        body = args.get("body", "")
        if not body:
            return {"error": "argument 'body' is required"}
        self.ledger.add_finding(self.run_id, self.agent, category, body)
        return {"ok": True}


def _wrap_feature_code(name: str, body: str) -> str:
    """Ensure feature code produces $OUTPUT_DIR/<name>.parquet.

    If the agent already does this, we leave it alone. Otherwise we provide
    a friendly preamble that exposes `df`, `target`, and a helper `save(s)`
    that writes the parquet artifact in the expected schema.
    """
    return textwrap.dedent(f"""
    # auto-generated wrapper for feature: {name}
    import os, json, sys
    import pandas as pd
    import numpy as np

    DATASET_PATH = os.environ["DATASET_PATH"]
    OUTPUT_DIR = os.environ["OUTPUT_DIR"]
    FEATURE_NAME = {name!r}

    if DATASET_PATH.endswith((".parquet", ".pq")):
        df = pd.read_parquet(DATASET_PATH)
    else:
        df = pd.read_csv(DATASET_PATH)

    def save(series):
        s = pd.Series(series, name=FEATURE_NAME).reset_index(drop=True)
        out = pd.DataFrame({{"row_index": np.arange(len(s)), FEATURE_NAME: s}})
        out.to_parquet(os.path.join(OUTPUT_DIR, FEATURE_NAME + ".parquet"),
                       index=False)
        print(json.dumps({{
            "feature": FEATURE_NAME,
            "dtype": str(out[FEATURE_NAME].dtype),
            "n_nan": int(out[FEATURE_NAME].isna().sum()),
            "n": int(len(out)),
        }}))

    # --- agent code below ---
    {textwrap.indent(body, "    ").lstrip()}
    """).strip() + "\n"
