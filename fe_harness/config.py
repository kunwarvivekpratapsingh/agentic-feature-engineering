"""Configuration schemas for fe_harness."""
from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field, field_validator


PROJECT_DIR_NAME = ".fe"
CONFIG_FILE = "config.yaml"


class TaskType(str, Enum):
    CLASSIFICATION = "classification"
    REGRESSION = "regression"
    FORECASTING = "forecasting"


class CVStrategy(str, Enum):
    KFOLD = "kfold"
    TIME_BASED = "time_based"


class Budget(BaseModel):
    max_tokens: int = 200_000
    max_cost_usd: float = 2.50
    per_call_timeout_s: int = 90


class SandboxConfig(BaseModel):
    image: str = "fe-sandbox:latest"
    timeout_s: int = 60
    memory_mb: int = 1024
    cpu_quota: float = 1.0
    network: bool = False


class FEConfig(BaseModel):
    project_name: str = "fe-project"
    dataset_path: Optional[str] = None       # single-table mode (legacy)
    target_column: Optional[str] = None
    task_type: TaskType = TaskType.CLASSIFICATION
    cv_strategy: CVStrategy = CVStrategy.KFOLD
    cv_folds: int = 5
    time_column: Optional[str] = None
    group_column: Optional[str] = None
    # Multi-table mode
    registry_path: Optional[str] = None      # path to registry.yaml
    ontology: str = "default"                # ontology name or path
    problem_statement: Optional[str] = None
    model: str = Field(default_factory=lambda: os.getenv("FE_MODEL", "gpt-5.2"))
    random_seed: int = 42
    budget: Budget = Field(default_factory=Budget)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)

    @field_validator("dataset_path")
    @classmethod
    def _dataset_exists(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not Path(v).expanduser().exists():
            raise ValueError(f"dataset_path does not exist: {v}")
        return str(Path(v).expanduser().resolve())

    @classmethod
    def load(cls, root: Path) -> "FEConfig":
        path = Path(root) / PROJECT_DIR_NAME / CONFIG_FILE
        if not path.exists():
            raise FileNotFoundError(
                f"No fe-harness project found at {root}. Run `fe init` first."
            )
        data = yaml.safe_load(path.read_text())
        return cls(**data)

    def save(self, root: Path) -> Path:
        proj = Path(root) / PROJECT_DIR_NAME
        proj.mkdir(parents=True, exist_ok=True)
        path = proj / CONFIG_FILE
        path.write_text(yaml.safe_dump(self.model_dump(mode="json"), sort_keys=False))
        return path


def project_dir(root: Path) -> Path:
    return Path(root) / PROJECT_DIR_NAME


def ensure_project_dir(root: Path) -> Path:
    p = project_dir(root)
    (p / "runs").mkdir(parents=True, exist_ok=True)
    (p / "features").mkdir(parents=True, exist_ok=True)
    (p / "traces").mkdir(parents=True, exist_ok=True)
    (p / "artifacts").mkdir(parents=True, exist_ok=True)
    return p
