# Agentic Feature Engineering Harness

A multi-agent harness (Understander → Hypothesiser → Decomposer → Coder →
Critic → Evaluator) powered by **GPT-5.2** that turns a free-text problem
statement + your data into a ranked, leakage-screened feature set —
explained step by step.

Use it from:

- **The CLI** — `fe init` / `fe run` for headless / CI usage
- **The Web UI** (FastAPI + React) — paste a problem statement, pick your data,
  hit **Launch run**, and watch every phase, agent message, tool call, and
  generated feature stream live in your browser.
- **Claude Code** — bundled slash commands in `.claude/commands/`.

## Quickstart (Web UI)

```bash
# backend + frontend run under supervisor in this repo
sudo supervisorctl restart backend frontend
open http://localhost:3000
```

Click **+ New run** in the sidebar. You'll get three modes:

1. **Bundled demo** — one-click multi-table payments fraud example
2. **Upload CSV** — single-table, you supply the target column
3. **My workspace** — point at *your own* folder with `registry.yaml`,
   `ontology.yaml`, and knowledge tables. See
   [Bring your own data &amp; knowledge](#-bring-your-own-data--knowledge) below.

The **Live** tab then streams every phase, every agent message, every tool call,
and the cumulative token/$ cost over Server-Sent Events.

## 🧭 Bring your own data & knowledge

The harness deliberately separates **data** from **domain knowledge** into two
files so you can plug it into any team's data warehouse without writing code:

```
my-workspace/
├── registry.yaml           ← which tables exist, their roles, schemas
├── ontology.yaml           ← what your domain actually *means*
└── data/
    ├── auth.parquet        ← fact table (one row per event you predict on)
    ├── customers.parquet   ← dim table
    ├── chargebacks.parquet ← lifecycle table (arrives late — leakage risk)
    └── mcc_lookup.csv      ← knowledge table (small reference)
```

In the UI, choose **My workspace** and paste the absolute path to this folder.
From the CLI: `fe init --registry /path/to/my-workspace/registry.yaml`.

### `registry.yaml` — describing your tables

```yaml
problem_statement: |
  Detect fraudulent card-not-present auths before approval.
  Cost ratio FN:FP = 50:1. Target recall@1%FPR.

ontology: my_payments     # name of the matching ontology.yaml

datasets:
  - name: auth
    role: fact            # the event you're predicting on
    path: data/auth.parquet
    primary_key: auth_id
    temporal_column: ts
    target: is_fraud
    grain: "one row per authorization request"

  - name: customers
    role: dim             # slowly changing dimension (joinable, no time)
    path: data/customers.parquet
    primary_key: customer_id

  - name: chargebacks
    role: lifecycle       # event that lands DAYS after the prediction
    path: data/chargebacks.parquet
    references: { auth_id: auth.auth_id }
    temporal_column: chargeback_ts
    arrival_lag_days: [3, 45]    # ← used by Critic to flag leakage

  - name: mcc_lookup
    role: knowledge       # small reference / hierarchy table
    path: data/mcc.csv
    description: "MCC → merchant category hierarchy"
```

Roles understood by the Knowledge Graph builder:

| role        | meaning                                                      |
|-------------|--------------------------------------------------------------|
| `fact`      | the table whose rows are training examples (has the target)  |
| `label`     | separate table holding labels keyed to fact rows             |
| `dim`       | slowly changing dimensions joinable into fact                |
| `lifecycle` | downstream events that arrive late — surfaced as leakage risk |
| `event`     | other time-stamped event streams to aggregate from           |
| `knowledge` | small reference / lookup tables injected into agent prompts  |

### `ontology.yaml` — encoding your domain knowledge

```yaml
name: my_payments

entities:
  - {key: customer,  kind: actor}
  - {key: merchant,  kind: actor}
  - {key: device,    kind: actor}
  - {key: auth,      kind: event}

relations:
  - {from: auth, to: customer, kind: owned_by, via: customer_id}
  - {from: auth, to: merchant, kind: at,       via: merchant_id}
  - {from: auth, to: device,   kind: from,     via: device_id}

# Reusable feature recipes the Decomposer can wire up
feature_families:
  velocity:
    description: "per-actor counts/sums over rolling windows"
    windows:    [5m, 1h, 24h, 7d]
    aggs:       [count, sum, mean]
    scopes:     [customer, device, merchant]
  chargeback_rate:
    description: "historical dispute ratio per merchant"
    scope: merchant
    horizon_days: 90
    leakage: "only use chargebacks with chargeback_ts < auth.ts"

# Critic enforces these. Any feature touching these columns/tables is rejected.
leakage_rules:
  - column: chargeback_ts
    reason: "Only known days after auth — direct label leakage."
  - table: chargebacks
    forbidden_unless_strictly_before: auth.ts

# Free-text glossary — injected into every agent prompt
glossary:
  CNP: "Card-not-present (no physical card swipe)"
  MCC: "Merchant Category Code, ISO 18245"
  velocity: "Count/amount of activity in a rolling window for an actor"
```

### Knowledge tables

Mark a dataset with `role: knowledge` and the harness will:

1. Profile it (rows, columns, sample values) like any other table
2. Surface its schema + the first 20 rows to **every agent prompt** so the LLM
   knows what the codes / hierarchies mean
3. Add `JOIN_KEY` edges to the knowledge graph so the Coder can use it in
   feature code

### When you want to add more knowledge later

- More tables → just append to `datasets:` in `registry.yaml`
- New domain concept → add to `entities:` / `relations:` / `feature_families:`
- New leak to forbid → add a rule under `leakage_rules:`
- New jargon → add to `glossary:`

No code changes required. Re-run from the UI — the new knowledge flows
through Understander → Hypothesiser → Critic automatically.

---

## CLI usage

```bash
pip install -e .
# add your key
echo 'EMERGENT_LLM_KEY=sk-emergent-...' >> .env
echo 'FE_MODEL=gpt-5.2' >> .env

# bring-your-own workspace
fe init --registry /path/to/my-workspace/registry.yaml
fe run -y

# single CSV
fe init --dataset examples/tabular_titanic.csv --target Survived
fe run -y

# export the ranked feature set as a stand-alone module
fe export --run <run_id> -o features.py
```

## Slash commands (Claude Code)

| Command          | Description                                                  |
|------------------|--------------------------------------------------------------|
| `/fe-init`       | scaffold project + register dataset/registry                 |
| `/fe-understand` | Understander agent: structured problem space                 |
| `/fe-hypothesise`| Hypothesiser agent: top-level hypotheses + KG evidence       |
| `/fe-decompose`  | Decomposer agent: sub-hypotheses bound to feature families   |
| `/fe-generate`   | Coder agent: feature functions executed in sandbox           |
| `/fe-critique`   | Critic agent: leakage / look-ahead / dtype review            |
| `/fe-rank`       | Evaluator: MI / shuffle-corr / stability / redundancy        |
| `/fe-report`     | write markdown + JSON report                                 |
| `/fe-run`        | full loop with approval gates                                |
| `/fe-export`     | emit a stand-alone `features.py` module                      |

## Sandbox

Each `run_python` / `write_feature` call runs in an ephemeral subprocess
(or Docker container when available) with memory + CPU caps and an
enforced timeout. Datasets are mounted read-only.

## Layout

```
fe_harness/                  # the Python package (CLI, agents, KG, sandbox, ledger)
backend/server.py            # FastAPI viewer + live-run API + SSE
backend/live_runs.py         # POST /runs/new, POST /runs/{id}/start, GET /runs/{id}/events
frontend/                    # React dashboard (Live tab, Hypotheses, KG, Features…)
examples/payments/           # bundled multi-table demo
.claude/commands/            # slash commands
```

## Notes

- **Model**: defaults to `gpt-5.2` via the Emergent Universal LLM key
  (`EMERGENT_LLM_KEY`). Override with `--model` or `FE_MODEL`.
- **Determinism**: feature scoring uses fixed seeds (`random_seed`, default 42).
- **No model training**: ranking uses non-training statistical signals only
  (MI, correlation lift over a shuffle baseline, fold-stability, redundancy).
- **Budgets**: each run has hard caps on total tokens and total USD (see
  `Budget` in `fe_harness/config.py`). Agents stop early when caps trip.

