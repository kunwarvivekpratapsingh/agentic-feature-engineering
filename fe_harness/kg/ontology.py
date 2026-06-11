"""Domain ontology loader + queries."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml


ONTOLOGY_DIR = Path(__file__).resolve().parent / "ontologies"


class Ontology:
    """Lightweight wrapper around the YAML ontology file."""

    def __init__(self, data: dict):
        self.data = data or {}

    @classmethod
    def load(cls, name_or_path: str) -> "Ontology":
        # accept "payments" → ontologies/payments.yaml, or a full path
        p = Path(name_or_path)
        if not p.exists():
            p = ONTOLOGY_DIR / f"{name_or_path}.yaml"
        if not p.exists():
            return cls({"name": "default",
                        "description": "no domain ontology",
                        "entities": {}, "concepts": {},
                        "feature_templates": {}, "leakage_hazards": {}})
        return cls(yaml.safe_load(p.read_text()))

    # ---- queries ----
    @property
    def name(self) -> str:
        return self.data.get("name", "default")

    def entities(self) -> dict:
        return self.data.get("entities", {})

    def concept(self, name: str) -> Optional[dict]:
        return self.data.get("concepts", {}).get(name)

    def feature_templates(self) -> dict:
        return self.data.get("feature_templates", {})

    def feature_template(self, name: str) -> Optional[dict]:
        return self.feature_templates().get(name)

    def leakage_hazards(self, key: str) -> Optional[dict]:
        return self.data.get("leakage_hazards", {}).get(key)

    def temporal_rules(self) -> list:
        return self.data.get("temporal_rules", [])

    def scheme_codes(self) -> dict:
        return self.data.get("scheme_codes", {})

    def is_leaky(self, column: str, target_key: str) -> dict:
        """Deterministic leakage check: does `column` appear in forbidden_columns?
        `column` can be "auth.issuer_score" or just "issuer_score"."""
        haz = self.leakage_hazards(target_key) or {}
        forbidden = haz.get("forbidden_columns", []) or []
        col_l = column.lower()
        for f in forbidden:
            if f.lower() == col_l or f.lower().endswith("." + col_l):
                return {"leaky": True, "reason": f"matches forbidden_column '{f}'",
                        "rule": target_key}
        # also check tables
        tables = haz.get("forbidden_tables", []) or []
        if "." in column:
            tbl = column.split(".", 1)[0].lower()
            if tbl in [t.lower() for t in tables]:
                return {"leaky": True,
                        "reason": f"column from forbidden table '{tbl}'",
                        "rule": target_key}
        return {"leaky": False, "reason": "", "rule": target_key}
