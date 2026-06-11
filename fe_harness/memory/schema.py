"""SQLite schema for fe_harness memory."""

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS runs (
  id              TEXT PRIMARY KEY,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL,
  phase           TEXT NOT NULL,
  status          TEXT NOT NULL,
  config_json     TEXT NOT NULL,
  state_json      TEXT NOT NULL DEFAULT '{}',
  total_tokens    INTEGER NOT NULL DEFAULT 0,
  total_cost_usd  REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS features (
  id              TEXT PRIMARY KEY,
  run_id          TEXT NOT NULL,
  name            TEXT NOT NULL,
  family          TEXT NOT NULL,
  status          TEXT NOT NULL,           -- proposed|implemented|rejected|ranked
  description     TEXT NOT NULL,
  rationale       TEXT,
  code            TEXT,
  artifact_path   TEXT,
  dtype           TEXT,
  score_json      TEXT NOT NULL DEFAULT '{}',
  rank            INTEGER,
  sub_hypothesis_id TEXT,
  family_role     TEXT,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS approvals (
  id              TEXT PRIMARY KEY,
  run_id          TEXT NOT NULL,
  phase           TEXT NOT NULL,
  prompt          TEXT NOT NULL,
  decision        TEXT,                    -- approved|rejected|edited|pending
  user_input      TEXT,
  created_at      TEXT NOT NULL,
  resolved_at     TEXT,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS findings (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id          TEXT NOT NULL,
  agent           TEXT NOT NULL,
  category        TEXT NOT NULL,
  body            TEXT NOT NULL,
  created_at      TEXT NOT NULL,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);

CREATE INDEX IF NOT EXISTS idx_features_run ON features(run_id);
CREATE INDEX IF NOT EXISTS idx_approvals_run ON approvals(run_id);
CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(run_id);

CREATE TABLE IF NOT EXISTS problem_spaces (
  id              TEXT PRIMARY KEY,
  run_id          TEXT NOT NULL,
  statement       TEXT NOT NULL,
  entities_json   TEXT NOT NULL DEFAULT '[]',
  decision        TEXT,
  outcome_metric  TEXT,
  candidate_target TEXT,
  temporal_origin TEXT,
  forbidden_tables_json TEXT NOT NULL DEFAULT '[]',
  forbidden_columns_json TEXT NOT NULL DEFAULT '[]',
  evidence_json   TEXT NOT NULL DEFAULT '{}',
  status          TEXT NOT NULL DEFAULT 'draft',
  created_at      TEXT NOT NULL,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS hypotheses (
  id              TEXT PRIMARY KEY,
  run_id          TEXT NOT NULL,
  problem_space_id TEXT,
  title           TEXT NOT NULL,
  statement       TEXT NOT NULL,
  rationale       TEXT,
  evidence_json   TEXT NOT NULL DEFAULT '{}',
  status          TEXT NOT NULL DEFAULT 'proposed',
  created_at      TEXT NOT NULL,
  FOREIGN KEY (run_id) REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS sub_hypotheses (
  id              TEXT PRIMARY KEY,
  run_id          TEXT NOT NULL,
  hypothesis_id   TEXT NOT NULL,
  title           TEXT NOT NULL,
  claim           TEXT NOT NULL,
  feature_families_json TEXT NOT NULL DEFAULT '[]',
  evidence_json   TEXT NOT NULL DEFAULT '{}',
  status          TEXT NOT NULL DEFAULT 'proposed',
  created_at      TEXT NOT NULL,
  FOREIGN KEY (run_id) REFERENCES runs(id),
  FOREIGN KEY (hypothesis_id) REFERENCES hypotheses(id)
);

CREATE TABLE IF NOT EXISTS datasets (
  run_id TEXT NOT NULL,
  name   TEXT NOT NULL,
  role   TEXT,
  path   TEXT NOT NULL,
  primary_key TEXT,
  temporal_column TEXT,
  grain  TEXT,
  arrival_lag_days TEXT,
  references_json TEXT,
  n_rows INTEGER DEFAULT 0,
  columns_json TEXT,
  PRIMARY KEY (run_id, name)
);

CREATE TABLE IF NOT EXISTS kg_nodes (
  run_id     TEXT NOT NULL,
  id         TEXT NOT NULL,
  kind       TEXT NOT NULL,
  label      TEXT NOT NULL,
  props_json TEXT,
  PRIMARY KEY (run_id, id)
);

CREATE TABLE IF NOT EXISTS kg_edges (
  run_id     TEXT NOT NULL,
  src        TEXT NOT NULL,
  dst        TEXT NOT NULL,
  kind       TEXT NOT NULL,
  props_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_kg_nodes_run ON kg_nodes(run_id);
CREATE INDEX IF NOT EXISTS idx_kg_edges_run ON kg_edges(run_id);
CREATE INDEX IF NOT EXISTS idx_hypotheses_run ON hypotheses(run_id);
CREATE INDEX IF NOT EXISTS idx_subhyp_hyp ON sub_hypotheses(hypothesis_id);
"""

# These run separately and tolerate "duplicate column" failures (idempotent
# migration for ledgers created by earlier versions).
MIGRATIONS = [
    "ALTER TABLE features ADD COLUMN sub_hypothesis_id TEXT",
    "ALTER TABLE features ADD COLUMN family_role TEXT",
]
