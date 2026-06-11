# Agentic Feature Engineering Harness

A Claude Code slash-command suite that orchestrates a multi-agent harness
(powered by **GPT-5.2**) to perform end-to-end feature engineering on
tabular and time-series datasets, with code execution in a Docker sandbox,
persistent SQLite memory, evals, JSONL traces, and human-in-the-loop
approval gates.

> Ships as a repo with `.claude/commands/*.md` + a Python harness package.
> Runs locally; no web UI. Output is a ranked feature set + markdown report.

## What it does

| Agent       | Role                                                                  | Tools                                   |
|-------------|------------------------------------------------------------------------|-----------------------------------------|
| Orchestrator| drives the `init → profile → plan → generate → critique → rank → report` state machine | all                                     |
| Profiler    | read-only EDA, target-leakage screen                                  | `read_dataset`, `run_python`, `log_finding` |
| Planner     | hypothesis generation grouped by family                               | `read_dataset`, `log_finding`           |
| Coder       | writes deterministic pandas/numpy feature functions, runs them in sandbox | `read_dataset`, `write_feature`, `list_features` |
| Critic      | adversarial review for leakage / look-ahead / dtype issues            | `list_features`, `run_python`, `log_finding` |
| Evaluator   | deterministic MI / shuffle-baseline corr / fold stability / redundancy pruning | _no LLM_                                |

## Install

```bash
pip install -e .              # editable install of the `fe_harness` package
# or
uv pip install -e .
```

Add your key to `.env` (Emergent Universal LLM key works out of the box):

```bash
EMERGENT_LLM_KEY=sk-emergent-...
FE_MODEL=gpt-5.2
```

## Quickstart on a bundled example

```bash
fe init --dataset examples/tabular_titanic.csv --target Survived --task classification
fe run -y
```

Or for the time-series dataset:

```bash
fe init --dataset examples/timeseries_sales.csv --target sales \
        --task forecasting --cv time_based --time-col date
fe run                  # interactive approval gates
```

Look at the report at `.fe/runs/<run_id>/report.md`.

## Slash commands

Place `.claude/commands/*.md` in your repo (already included). From a Claude Code
session, the following slash commands are available:

| Command         | Description                                                          |
|-----------------|----------------------------------------------------------------------|
| `/fe-init`      | scaffold project + register dataset / target / task / CV             |
| `/fe-profile`   | Profiler agent: read-only EDA + leakage screen                       |
| `/fe-plan`      | Planner agent: hypothesis families                                   |
| `/fe-generate`  | Coder agent: feature functions executed in sandbox                   |
| `/fe-critique`  | Critic agent: adversarial review                                     |
| `/fe-rank`      | Evaluator: MI / shuffle-corr / stability / redundancy                |
| `/fe-approve`   | resolve pending HITL approvals                                       |
| `/fe-report`    | write markdown + JSON report                                         |
| `/fe-run`       | orchestrate the full loop with approval gates                        |
| `/fe-resume`    | resume a prior run from its saved phase                              |
| `/fe-trace`     | view token usage, tool calls, agent transitions, costs               |

## Sandbox

Each call to `run_python` or `write_feature` is executed in an ephemeral container
built from `docker/Dockerfile.sandbox` (preloaded with `pandas`, `polars`, `numpy`,
`scipy`, `scikit-learn` stats, `pyarrow`). The container is run with
`--network none`, dataset mounted read-only, output dir writable, memory caps,
and an enforced timeout.

When Docker isn't available (CI, dev containers), the harness automatically
falls back to a hardened **subprocess** runner that uses `resource.setrlimit`
for memory + CPU caps and an isolated working directory.

Build the image once:

```bash
docker build -f docker/Dockerfile.sandbox -t fe-sandbox:latest .
```

## Layout

```
.claude/commands/         # slash command markdown
fe_harness/
  agents/                 # orchestrator + profiler/planner/coder/critic/evaluator
  tools/                  # run_python, read_dataset, write_feature, ...
  sandbox/                # docker / subprocess runner
  memory/                 # SQLite ledger (runs, features, approvals, findings)
  trace/                  # JSONL writer
  state/                  # phase state machine
  evals/                  # MI, correlation, stability, redundancy
  config.py
  llm.py                  # GPT-5.2 client + tool-call loop + token accounting
  report.py
  cli.py                  # Typer CLI entry
docker/Dockerfile.sandbox
examples/
  tabular_titanic.csv
  timeseries_sales.csv
tests/test_harness.py
```

## Notes

- **Model**: defaults to `gpt-5.2` via the Emergent Universal LLM key
  (`EMERGENT_LLM_KEY`). Override with `--model` or `FE_MODEL`.
- **Determinism**: feature scoring uses fixed seeds (`random_seed`, default 42).
  Per-feature code must be deterministic — the Critic rejects anything that
  smells non-deterministic.
- **No model training**: ranking uses non-training statistical signals only
  (MI, correlation lift over a shuffle baseline, fold-stability, redundancy).
- **Budgets**: each run has hard caps on total tokens and total USD (see
  `Budget` in `fe_harness/config.py`). Agents stop early when caps trip.
