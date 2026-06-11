"""Tool registry: maps OpenAI-style function specs to handlers."""
from __future__ import annotations

from typing import Callable

from .builtins import ToolContext
from .kg_tools import KGTools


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
                    "sub_hypothesis_id": {"type": "string"},
                    "family_role": {"type": "string",
                                    "enum": ["primary", "control", "robustness"]},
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
    # ------ Knowledge graph ------
    "kg_summary": {"type": "function", "function": {
        "name": "kg_summary",
        "description": "Counts of nodes/edges in the schema knowledge graph.",
        "parameters": {"type": "object", "properties": {}}}},
    "kg_tables": {"type": "function", "function": {
        "name": "kg_tables",
        "description": "List registered tables with role, PK, temporal column, FKs, n_rows.",
        "parameters": {"type": "object", "properties": {}}}},
    "kg_columns": {"type": "function", "function": {
        "name": "kg_columns",
        "description": "List columns of a registered table with dtype, n_missing, n_unique.",
        "parameters": {"type": "object",
                       "properties": {"table": {"type": "string"}},
                       "required": ["table"]}}},
    "kg_join_path": {"type": "function", "function": {
        "name": "kg_join_path",
        "description": "Shortest column-level join path between two tables (via FKs).",
        "parameters": {"type": "object",
                       "properties": {"from_table": {"type": "string"},
                                      "to_table": {"type": "string"}},
                       "required": ["from_table", "to_table"]}}},
    "kg_entities": {"type": "function", "function": {
        "name": "kg_entities",
        "description": "Domain entities from the ontology (cardholder, merchant, device, ...) with their representing columns.",
        "parameters": {"type": "object", "properties": {}}}},
    "kg_concept": {"type": "function", "function": {
        "name": "kg_concept",
        "description": "Fetch one concept (MCC, BIN, AVS, ThreeDS, ...) from the ontology.",
        "parameters": {"type": "object",
                       "properties": {"name": {"type": "string"}},
                       "required": ["name"]}}},
    "kg_feature_templates": {"type": "function", "function": {
        "name": "kg_feature_templates",
        "description": "Feature-family templates (velocity, amount_zscore, ...) optionally filtered by entity.",
        "parameters": {"type": "object",
                       "properties": {"entity": {"type": "string"}}}}},
    "kg_leakage_hazards": {"type": "function", "function": {
        "name": "kg_leakage_hazards",
        "description": "Fetch a leakage-hazard rule (forbidden tables, columns, joins) by key — e.g. 'fraud_at_auth_time'.",
        "parameters": {"type": "object",
                       "properties": {"key": {"type": "string"}},
                       "required": ["key"]}}},
    "kg_is_leaky": {"type": "function", "function": {
        "name": "kg_is_leaky",
        "description": "Deterministic check: would this column violate the given hazard?",
        "parameters": {"type": "object",
                       "properties": {"column": {"type": "string"},
                                      "hazard_key": {"type": "string"}},
                       "required": ["column", "hazard_key"]}}},
    "kg_sample_evidence": {"type": "function", "function": {
        "name": "kg_sample_evidence",
        "description": "Return a sample of real rows + lightweight stats from a registered table. USE THIS before recording any hypothesis or problem space.",
        "parameters": {"type": "object",
                       "properties": {"table": {"type": "string"},
                                      "columns": {"type": "array", "items": {"type": "string"}},
                                      "n": {"type": "integer", "minimum": 1, "maximum": 100},
                                      "where": {"type": "string"}},
                       "required": ["table"]}}},
    # ------ Record structured outputs ------
    "record_problem_space": {"type": "function", "function": {
        "name": "record_problem_space",
        "description": "Persist the structured problem space. `evidence` is required and must come from real data tool calls.",
        "parameters": {"type": "object",
                       "properties": {
                           "statement": {"type": "string"},
                           "entities": {"type": "array", "items": {"type": "string"}},
                           "decision": {"type": "string"},
                           "outcome_metric": {"type": "string"},
                           "candidate_target": {"type": "string"},
                           "temporal_origin": {"type": "string"},
                           "forbidden_tables": {"type": "array", "items": {"type": "string"}},
                           "forbidden_columns": {"type": "array", "items": {"type": "string"}},
                           "evidence": {"type": "object"}},
                       "required": ["entities", "decision", "candidate_target",
                                    "temporal_origin", "evidence"]}}},
    "record_hypothesis": {"type": "function", "function": {
        "name": "record_hypothesis",
        "description": "Persist one top-level hypothesis. `evidence` must be non-empty and data-backed.",
        "parameters": {"type": "object",
                       "properties": {
                           "title": {"type": "string"},
                           "statement": {"type": "string"},
                           "rationale": {"type": "string"},
                           "evidence": {"type": "object"}},
                       "required": ["title", "statement", "evidence"]}}},
    "record_sub_hypothesis": {"type": "function", "function": {
        "name": "record_sub_hypothesis",
        "description": "Persist one sub-hypothesis under a parent hypothesis. Must include feature_families drawn from kg_feature_templates.",
        "parameters": {"type": "object",
                       "properties": {
                           "hypothesis_id": {"type": "string"},
                           "title": {"type": "string"},
                           "claim": {"type": "string"},
                           "feature_families": {"type": "array", "items": {"type": "string"}},
                           "evidence": {"type": "object"}},
                       "required": ["hypothesis_id", "title", "claim",
                                    "feature_families", "evidence"]}}},
    "list_hypotheses": {"type": "function", "function": {
        "name": "list_hypotheses",
        "description": "List recorded hypotheses for the active run.",
        "parameters": {"type": "object", "properties": {}}}},
    "list_sub_hypotheses": {"type": "function", "function": {
        "name": "list_sub_hypotheses",
        "description": "List recorded sub-hypotheses, optionally filtered by parent hypothesis_id.",
        "parameters": {"type": "object",
                       "properties": {"hypothesis_id": {"type": "string"}}}}},
}


class ToolRegistry:
    def __init__(self, context: ToolContext, allowed: list[str]):
        self.context = context
        self.allowed = allowed
        self._kg = KGTools(context)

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
            # KG + record_* handlers
            "kg_summary": self._kg.kg_summary,
            "kg_tables": self._kg.kg_tables,
            "kg_columns": self._kg.kg_columns,
            "kg_join_path": self._kg.kg_join_path,
            "kg_entities": self._kg.kg_entities,
            "kg_concept": self._kg.kg_concept,
            "kg_feature_templates": self._kg.kg_feature_templates,
            "kg_leakage_hazards": self._kg.kg_leakage_hazards,
            "kg_is_leaky": self._kg.kg_is_leaky,
            "kg_sample_evidence": self._kg.kg_sample_evidence,
            "record_problem_space": self._kg.record_problem_space,
            "record_hypothesis": self._kg.record_hypothesis,
            "record_sub_hypothesis": self._kg.record_sub_hypothesis,
            "list_hypotheses": self._kg.list_hypotheses,
            "list_sub_hypotheses": self._kg.list_sub_hypotheses,
        }
        return {n: mapping[n] for n in self.allowed if n in mapping}


def build_registry(context: ToolContext, allowed: list[str]) -> ToolRegistry:
    return ToolRegistry(context, allowed)
