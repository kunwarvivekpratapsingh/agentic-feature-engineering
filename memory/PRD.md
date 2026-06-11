# Agentic Feature Engineering Harness — PRD

## Original problem statement
Claude Code slash-command suite that orchestrates a multi-agent harness (GPT-5.2) for
end-to-end feature engineering on tabular & time-series datasets, with Docker
sandbox, SQLite memory, JSONL traces, deterministic evals, and HITL approval gates.
Ships as a repo with `.claude/commands/*.md` + a Python harness package. No web UI.

## Personas
- Data scientists / ML engineers wanting an agent to propose, implement, and rank
  features for them with full traceability and control.

## Core requirements (static)
- 11 slash commands: `/fe-init /fe-profile /fe-plan /fe-generate /fe-critique
  /fe-rank /fe-approve /fe-report /fe-run /fe-resume /fe-trace`.
- 6 agents (Orchestrator, Profiler, Planner, Coder, Critic, Evaluator).
- Tool registry: `run_python`, `read_dataset`, `write_feature`, `list_features`,
  `query_state`, `request_approval`, `log_finding`.
- Sandbox: Docker preferred; subprocess fallback with `resource` limits.
- Memory: SQLite (`runs`, `features`, `approvals`, `findings`).
- Trace: JSONL per run (turn, agent, prompt hash, tool calls, tokens, cost, latency).
- State machine with HITL gates after `profile`, `plan`, `critique`.
- Budget caps (tokens + USD) with hard stops.
- Deterministic eval (MI, shuffle-baseline correlation, fold stability, redundancy
  prune). NO model training.

## Tech stack
- Python 3.11+ (Docker sandbox image uses 3.12).
- `emergentintegrations` LlmChat wrapping OpenAI (GPT-5.2) via Emergent Universal LLM Key.
- Typer + Rich (terminal UX), Pydantic v2 (config), PyYAML, SQLite stdlib.
- pandas / polars / numpy / scipy / scikit-learn (stats only) / pyarrow.

## Implemented (Feb 2026)
- ✅ Phase 1: scaffolding, config (Pydantic), SQLite schema + ledger, sandbox
  (docker + subprocess fallback), JSONL trace writer, GPT-5.2 client wrapper
  with async tool-call loop and token+cost accounting.
- ✅ Phase 2: state machine with approval-gate phases, Profiler & Planner agents,
  `/fe-init /fe-profile /fe-plan` wired e2e.
- ✅ Phase 3: Coder agent with sandboxed feature execution and ledger writes,
  Critic agent with leakage / look-ahead / dtype checks, `/fe-generate
  /fe-critique`.
- ✅ Phase 4: deterministic Evaluator (MI, shuffle-baseline corr, fold stability,
  redundancy prune), markdown + JSON report, `/fe-rank /fe-report`.
- ✅ Phase 5: HITL gates, `/fe-approve /fe-run /fe-resume`, budget guardrails,
  `/fe-trace` viewer, 7 pytest unit tests passing.
- ✅ Bundled example datasets: tabular_titanic.csv (60 rows) + timeseries_sales.csv
  (1,440 rows).
- ✅ `.claude/commands/*.md` × 11 slash command files.
- ✅ Verified end-to-end on titanic example: ~136K tokens, $0.24, full pipeline
  (profile → plan → generate → critique → rank → report) completed.

## Backlog (P1)
- Multi-model provider interface (Claude, Gemini) — currently single-provider GPT-5.2.
- Larger dataset streaming (parquet chunks).
- Inline approval message UX in Claude Code session (currently CLI prompt).
- Export ranked features as a standalone Python module the user can drop into
  their pipeline.
- Golden-trace regression tests pinned to a stable model snapshot.

## Backlog (P2)
- Polars-native feature execution path for very large datasets.
- Sandbox cgroups v2 enforcement when host supports it.
- Trace visualisation (HTML/Sankey of agent transitions).
