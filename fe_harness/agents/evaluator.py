"""Evaluator: quantitative ranking. No LLM judgment on the scores themselves.

This agent is deterministic Python — it does NOT call the LLM. We expose it as
an agent in the orchestrator pipeline for consistency, but ranking is pure code.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import pandas as pd

from ..config import FEConfig
from ..evals.scoring import rank_all
from ..memory import FeatureLedger
from ..trace import TraceWriter


class EvaluatorAgent:
    name = "evaluator"

    def run(self, *, config: FEConfig, run_id: str, ledger: FeatureLedger,
            trace: TraceWriter) -> dict:
        trace.next_turn()
        trace.write("agent_start", self.name,
                    {"mode": "deterministic"})

        feats = ledger.list_features(run_id, status="implemented")
        if not feats:
            trace.write("agent_done", self.name,
                        {"reason": "no implemented features"})
            return {"ranked": 0, "kept": 0}

        # Load dataset target
        dpath = Path(config.dataset_path)
        if dpath.suffix in {".parquet", ".pq"}:
            df = pd.read_parquet(dpath)
        else:
            df = pd.read_csv(dpath)

        # Target resolution.
        y: Optional[pd.Series] = None
        if config.target_column and config.target_column in df.columns:
            y = df[config.target_column]
        else:
            # Multi-table mode: derive target from any registered "label" table
            # that has a FK to the fact table.
            datasets = ledger.list_datasets(run_id)
            label_tables = [d for d in datasets if d.get("role") == "label"]
            fact_tables = [d for d in datasets if d.get("role") == "fact"]
            if label_tables and fact_tables:
                fact = fact_tables[0]
                fact_pk = fact.get("primary_key")
                label = label_tables[0]
                refs = label.get("references") or {}
                # find which column in label points to fact_pk
                fk_col = None
                for src_col, tgt in refs.items():
                    if tgt == f"{fact['name']}.{fact_pk}":
                        fk_col = src_col
                        break
                if fact_pk and fk_col:
                    try:
                        from ..datasets import load_table
                        from ..datasets.registry import DatasetSpec
                        from pathlib import Path as _P
                        reg_dir = (_P(config.registry_path).resolve().parent
                                   if config.registry_path else None)
                        ldf = load_table(
                            DatasetSpec(name=label["name"], path=label["path"]),
                            _P(config.dataset_path).parent,
                            registry_dir=reg_dir,
                        )
                        labeled = set(ldf[fk_col].astype(str).tolist())
                        y = df[fact_pk].astype(str).isin(labeled).astype(int)
                        trace.write("target_derived", self.name, {
                            "method": "label_table_membership",
                            "fact": fact["name"], "label": label["name"],
                            "positive_rate": float(y.mean())})
                    except Exception as e:
                        trace.write("error", self.name,
                                    {"error": f"target derivation failed: {e}"})

        if y is None:
            trace.write("agent_done", self.name,
                        {"reason": "no target available"})
            return {"ranked": 0, "kept": 0,
                    "error": "no target_column and could not derive from label table"}

        # Load feature columns
        feature_frames: dict[str, pd.Series] = {}
        for f in feats:
            if not f.artifact_path:
                continue
            try:
                fdf = pd.read_parquet(f.artifact_path)
                if f.name in fdf.columns and len(fdf) == len(df):
                    feature_frames[f.name] = fdf[f.name].reset_index(drop=True)
            except Exception:
                continue

        ranked = rank_all(
            features=feature_frames,
            y=y.reset_index(drop=True),
            task_type=config.task_type.value,
            cv_folds=config.cv_folds,
            cv_strategy=config.cv_strategy.value,
            time_index=(df[config.time_column].reset_index(drop=True)
                        if config.time_column and config.time_column in df.columns
                        else None),
            random_seed=config.random_seed,
        )

        for i, item in enumerate(ranked, start=1):
            rec = ledger.get_feature_by_name(run_id, item["name"])
            if not rec:
                continue
            ledger.update_feature(
                rec.id,
                rank=i,
                status="ranked",
                score_json=json.dumps(item["scores"]),
            )

        trace.write("agent_done", self.name,
                    {"ranked": len(ranked),
                     "kept": sum(1 for r in ranked
                                 if r["scores"].get("retained", True))})
        return {"ranked": len(ranked)}
