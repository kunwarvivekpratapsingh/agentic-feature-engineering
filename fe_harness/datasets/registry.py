"""Multi-table dataset registry."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd
import yaml


@dataclass
class DatasetSpec:
    name: str
    path: str
    role: str = "fact"   # fact | dimension | label | lifecycle
    primary_key: Optional[str] = None
    temporal_column: Optional[str] = None
    grain: str = ""
    references: dict = field(default_factory=dict)   # {col: "other_table.other_col"}
    arrival_lag_days: Optional[list] = None
    n_rows: int = 0
    columns: list = field(default_factory=list)      # populated after load


@dataclass
class Registry:
    problem_statement: str = ""
    ontology: str = "default"
    datasets: list = field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: Path) -> "Registry":
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"registry not found: {p}")
        data = yaml.safe_load(p.read_text())
        ds = [DatasetSpec(**d) for d in data.get("datasets", [])]
        return cls(
            problem_statement=data.get("problem_statement", "").strip(),
            ontology=data.get("ontology", "default"),
            datasets=ds,
        )

    def get(self, name: str) -> DatasetSpec:
        for d in self.datasets:
            if d.name == name:
                return d
        raise KeyError(name)

    def names(self) -> list[str]:
        return [d.name for d in self.datasets]

    def to_dict(self) -> dict:
        return {
            "problem_statement": self.problem_statement,
            "ontology": self.ontology,
            "datasets": [d.__dict__ for d in self.datasets],
        }


def load_table(spec: DatasetSpec, project_root: Path,
               registry_dir: Optional[Path] = None) -> pd.DataFrame:
    p = Path(spec.path)
    if not p.is_absolute():
        repo_root = Path(__file__).resolve().parents[2]
        candidates = [repo_root / spec.path]
        if registry_dir is not None:
            candidates.extend([
                registry_dir / spec.path,
                registry_dir.parent / spec.path,
                registry_dir.parent.parent / spec.path,
            ])
        candidates.append(project_root / spec.path)
        for c in candidates:
            if c.exists():
                p = c
                break
        else:
            raise FileNotFoundError(
                f"dataset path not found: {p} "
                f"(searched: {[str(c) for c in candidates]})")
    if p.suffix in {".parquet", ".pq"}:
        return pd.read_parquet(p)
    return pd.read_csv(p)


def profile_registry(reg: Registry, project_root: Path,
                     registry_dir: Optional[Path] = None) -> Registry:
    """Populate n_rows + column list for each dataset (cheap; one read per table)."""
    for d in reg.datasets:
        try:
            df = load_table(d, project_root, registry_dir)
            d.n_rows = int(len(df))
            d.columns = [
                {"name": c, "dtype": str(df[c].dtype),
                 "n_missing": int(df[c].isna().sum()),
                 "n_unique": int(df[c].nunique(dropna=True))}
                for c in df.columns
            ]
        except Exception as e:
            d.n_rows = -1
            d.columns = [{"error": str(e)}]
    return reg
