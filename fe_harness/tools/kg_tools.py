"""KG + Problem-space + Hypothesis tool handlers (attached to ToolContext)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from ..datasets import load_table
from ..kg import (
    Ontology,
    graph_summary,
    join_path as _join_path,
    load_graph,
    tables_for_entity as _tables_for_entity,
)


class KGTools:
    """Mixin-style tool handlers; instantiated alongside ToolContext."""

    def __init__(self, ctx):
        self.ctx = ctx
        self._ont = None
        self._g = None

    @property
    def ontology(self) -> Ontology:
        if self._ont is None:
            self._ont = Ontology.load(self.ctx.config.ontology)
        return self._ont

    @property
    def graph(self):
        if self._g is None:
            self._g = load_graph(self.ctx.ledger, self.ctx.run_id)
        return self._g

    # ---------- schema graph ----------
    def kg_summary(self, args: dict) -> dict:
        return graph_summary(self.graph)

    def kg_tables(self, args: dict) -> dict:
        ds = self.ctx.ledger.list_datasets(self.ctx.run_id)
        return {"tables": [
            {"name": d["name"], "role": d["role"], "path": d["path"],
             "primary_key": d["primary_key"],
             "temporal_column": d["temporal_column"],
             "grain": d["grain"], "arrival_lag_days": d["arrival_lag_days"],
             "references": d["references"], "n_rows": d["n_rows"],
             "n_columns": len(d["columns"])}
            for d in ds
        ]}

    def kg_columns(self, args: dict) -> dict:
        table = args.get("table", "")
        ds = self.ctx.ledger.list_datasets(self.ctx.run_id)
        for d in ds:
            if d["name"] == table:
                return {"table": table, "columns": d["columns"]}
        return {"error": f"table '{table}' not registered"}

    def kg_join_path(self, args: dict) -> dict:
        f = args.get("from_table", "")
        t = args.get("to_table", "")
        if not f or not t:
            return {"error": "from_table and to_table required"}
        return {"from": f, "to": t, "path": _join_path(self.graph, f, t)}

    def kg_entities(self, args: dict) -> dict:
        ents = self.ontology.entities()
        out = []
        for name, meta in ents.items():
            out.append({
                "name": name,
                "represented_by": meta.get("represented_by", []),
                "typical_features": meta.get("typical_features", []),
                "tables": _tables_for_entity(self.graph, name),
            })
        return {"entities": out}

    def kg_concept(self, args: dict) -> dict:
        name = args.get("name", "")
        c = self.ontology.concept(name)
        if not c:
            return {"error": f"concept '{name}' not found",
                    "available": list(self.ontology.data.get("concepts", {}).keys())}
        return {"name": name, **c}

    def kg_feature_templates(self, args: dict) -> dict:
        entity = (args.get("entity") or "").lower()
        all_tpl = self.ontology.feature_templates()
        out = []
        for name, meta in all_tpl.items():
            ents = [e.lower() for e in (meta.get("default_entities") or [])]
            pairs = meta.get("default_pairs") or []
            if entity:
                # match if entity appears in default_entities or any default_pair
                pair_match = any(entity in [str(p).lower() for p in pp] for pp in pairs)
                if entity not in ents and not pair_match:
                    continue
            out.append({"name": name, **meta})
        return {"templates": out, "filter_entity": entity or None}

    def kg_leakage_hazards(self, args: dict) -> dict:
        key = args.get("key", "")
        h = self.ontology.leakage_hazards(key)
        if not h:
            return {"error": f"hazard '{key}' not found",
                    "available": list(
                        self.ontology.data.get("leakage_hazards", {}).keys())}
        return {"key": key, **h}

    def kg_is_leaky(self, args: dict) -> dict:
        col = args.get("column", "")
        key = args.get("hazard_key", "")
        if not col or not key:
            return {"error": "column and hazard_key required"}
        return self.ontology.is_leaky(col, key)

    def kg_sample_evidence(self, args: dict) -> dict:
        table = args.get("table", "")
        cols = args.get("columns") or []
        n = max(1, min(int(args.get("n", 10)), 100))
        where = args.get("where", "").strip()
        ds = self.ctx.ledger.list_datasets(self.ctx.run_id)
        spec = next((d for d in ds if d["name"] == table), None)
        if not spec:
            return {"error": f"table '{table}' not registered"}
        try:
            from ..datasets.registry import DatasetSpec
            reg_dir = (Path(self.ctx.config.registry_path).resolve().parent
                       if self.ctx.config.registry_path else None)
            df = load_table(DatasetSpec(name=spec["name"], path=spec["path"]),
                            Path(self.ctx.root), registry_dir=reg_dir)
        except Exception as e:
            return {"error": f"could not load table: {e}"}
        if where:
            try:
                df = df.query(where)
            except Exception as e:
                return {"error": f"where filter failed: {e}"}
        if cols:
            keep = [c for c in cols if c in df.columns]
            df = df[keep] if keep else df
        sample = df.head(n).to_dict(orient="records")
        return {
            "table": table, "n_total": int(len(df)),
            "columns_returned": list(df.columns)[:30],
            "sample_rows": sample,
            "stats": _stats(df),
        }

    # ---------- record (writes) ----------
    def record_problem_space(self, args: dict) -> dict:
        statement = (args.get("statement") or
                     self.ctx.config.problem_statement or "").strip()
        evidence = args.get("evidence") or {}
        if not statement:
            return {"error": "statement is required"}
        if not evidence or evidence in ({}, {"": ""}):
            return {"error": "evidence is required (call kg_sample_evidence first)"}
        pid = self.ctx.ledger.create_problem_space(
            run_id=self.ctx.run_id,
            statement=statement,
            entities=args.get("entities") or [],
            decision=args.get("decision") or "",
            outcome_metric=args.get("outcome_metric") or "",
            candidate_target=args.get("candidate_target") or "",
            temporal_origin=args.get("temporal_origin") or "",
            forbidden_tables=args.get("forbidden_tables") or [],
            forbidden_columns=args.get("forbidden_columns") or [],
            evidence=evidence,
        )
        return {"problem_space_id": pid, "status": "draft"}

    def record_hypothesis(self, args: dict) -> dict:
        title = (args.get("title") or "").strip()
        statement = (args.get("statement") or "").strip()
        evidence = args.get("evidence") or {}
        if not title or not statement:
            return {"error": "title and statement required"}
        if not evidence:
            return {"error": "evidence required — ground the hypothesis in data first"}
        ps = self.ctx.ledger.get_problem_space(self.ctx.run_id)
        ps_id = ps["id"] if ps else None
        hid = self.ctx.ledger.add_hypothesis(
            run_id=self.ctx.run_id, problem_space_id=ps_id,
            title=title, statement=statement,
            rationale=args.get("rationale") or "",
            evidence=evidence,
        )
        return {"hypothesis_id": hid, "status": "proposed"}

    def record_sub_hypothesis(self, args: dict) -> dict:
        hyp_id = (args.get("hypothesis_id") or "").strip()
        title = (args.get("title") or "").strip()
        claim = (args.get("claim") or "").strip()
        families = args.get("feature_families") or []
        evidence = args.get("evidence") or {}
        if not hyp_id or not title or not claim:
            return {"error": "hypothesis_id, title, claim required"}
        if not families:
            return {"error": "feature_families list required"}
        if not evidence:
            return {"error": "evidence required"}
        sid = self.ctx.ledger.add_sub_hypothesis(
            run_id=self.ctx.run_id, hypothesis_id=hyp_id,
            title=title, claim=claim,
            feature_families=families, evidence=evidence,
        )
        return {"sub_hypothesis_id": sid, "status": "proposed"}

    def list_hypotheses(self, args: dict) -> dict:
        rows = self.ctx.ledger.list_hypotheses(self.ctx.run_id)
        return {"count": len(rows), "hypotheses": [
            {"id": r["id"], "title": r["title"], "statement": r["statement"],
             "status": r["status"]} for r in rows
        ]}

    def list_sub_hypotheses(self, args: dict) -> dict:
        rows = self.ctx.ledger.list_sub_hypotheses(
            self.ctx.run_id, hypothesis_id=args.get("hypothesis_id"))
        return {"count": len(rows), "sub_hypotheses": [
            {"id": r["id"], "hypothesis_id": r["hypothesis_id"],
             "title": r["title"], "claim": r["claim"],
             "feature_families": r["feature_families"],
             "status": r["status"]} for r in rows
        ]}


def _stats(df: pd.DataFrame) -> dict:
    """Lightweight stats helper used by kg_sample_evidence."""
    try:
        return {
            "shape": list(df.shape),
            "dtypes": {c: str(df[c].dtype) for c in df.columns[:30]},
            "missing": {c: int(df[c].isna().sum()) for c in df.columns[:30]},
            "describe": json.loads(
                df.describe(include="all").head(8).to_json()),
        }
    except Exception:
        return {"shape": list(df.shape)}
