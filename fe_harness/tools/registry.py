"""Tool registry: maps OpenAI-style function specs to handlers."""
from __future__ import annotations

from typing import Callable

from .builtins import ToolContext


TOOL_SPECS: dict[str, dict] = {
    "run_python": {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": (
                "Execute a Python script in the read-only sandbox. The script "
                "receives env vars DATASET_PATH (read-only dataset) and "
                "OUTPUT_DIR (writable). Network is disabled. Use for EDA, "
                "profiling, and exploratory checks (NOT for declaring new "
                "features — use write_feature for that)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string",
                             "description": "Full Python source to execute."}
                },
                "required": ["code"],
            },
        },
    },
    "read_dataset": {
        "type": "function",
        "function": {
            "name": "read_dataset",
            "description": ("Return dataset path, shape, column dtypes, "
                            "missingness, cardinality, and the first N rows."),
            "parameters": {
                "type": "object",
                "properties": {
                    "rows": {"type": "integer", "minimum": 1, "maximum": 200,
                             "default": 5},
                },
            },
        },
    },
    "write_feature": {
        "type": "function",
        "function": {
            "name": "write_feature",
            "description": (
                "Declare a new feature. Provide snake_case `name`, `family` "
                "(aggregation|lag|rolling|encoding|interaction|datetime|other),"
                " `description`, `rationale`, and `code`. Code body has access "
                "to `df` (the dataset as a pandas DataFrame) and must call "
                "`save(series_or_array)` with the feature column. The harness "
                "wraps your code, runs it in the sandbox, persists the "
                "parquet artifact, and records the feature in the ledger."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "family": {"type": "string",
                               "enum": ["aggregation", "lag", "rolling",
                                        "encoding", "interaction", "datetime",
                                        "other"]},
                    "description": {"type": "string"},
                    "rationale": {"type": "string"},
                    "code": {"type": "string",
                             "description": ("Python feature body. Use `df` "
                                             "and call `save(series)`.")},
                },
                "required": ["name", "family", "description", "code"],
            },
        },
    },
    "list_features": {
        "type": "function",
        "function": {
            "name": "list_features",
            "description": "List features in the ledger, optionally filtered by status.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string",
                               "enum": ["proposed", "implemented",
                                        "rejected", "ranked"]},
                },
            },
        },
    },
    "query_state": {
        "type": "function",
        "function": {
            "name": "query_state",
            "description": ("Get current run phase, status, feature counts, "
                            "and recent findings."),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    "request_approval": {
        "type": "function",
        "function": {
            "name": "request_approval",
            "description": ("Pause the run and ask the user for approval "
                            "before proceeding."),
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string"},
                    "phase": {"type": "string"},
                },
                "required": ["message"],
            },
        },
    },
    "log_finding": {
        "type": "function",
        "function": {
            "name": "log_finding",
            "description": ("Record a short finding (insight, warning, "
                            "potential leakage, etc.) in the run trace."),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string",
                                 "enum": ["insight", "warning", "leakage",
                                          "rejection", "note"]},
                    "body": {"type": "string"},
                },
                "required": ["body"],
            },
        },
    },
}


class ToolRegistry:
    def __init__(self, context: ToolContext, allowed: list[str]):
        self.context = context
        self.allowed = allowed

    def specs(self) -> list[dict]:
        return [TOOL_SPECS[n] for n in self.allowed if n in TOOL_SPECS]

    def handlers(self) -> dict[str, Callable[[dict], dict]]:
        mapping = {
            "run_python": self.context.run_python,
            "read_dataset": self.context.read_dataset,
            "write_feature": self.context.write_feature,
            "list_features": self.context.list_features,
            "query_state": self.context.query_state,
            "request_approval": self.context.request_approval,
            "log_finding": self.context.log_finding,
        }
        return {n: mapping[n] for n in self.allowed if n in mapping}


def build_registry(context: ToolContext, allowed: list[str]) -> ToolRegistry:
    return ToolRegistry(context, allowed)
