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
"""
