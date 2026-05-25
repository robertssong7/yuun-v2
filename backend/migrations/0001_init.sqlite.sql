-- Yuun v2 — initial schema, SQLite flavour.
-- Mirrors backend/migrations/0001_init.sql (Postgres flavour) for the
-- single-user pilot's local runtime.  Same column names, same semantics.

CREATE TABLE IF NOT EXISTS pilot_user (
  id TEXT PRIMARY KEY,
  display_name TEXT,
  fitzpatrick_band TEXT CHECK (fitzpatrick_band IN ('I','II','III','IV','V','VI')),
  age_band TEXT CHECK (age_band IN ('18-25','26-35','36-45','46-55','56-65','66+')),
  gender_presentation TEXT,
  onboarding_complete INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES pilot_user(id) ON DELETE CASCADE,
  captured_at TEXT NOT NULL DEFAULT (datetime('now')),
  image_storage_path TEXT,
  capture_quality_score INTEGER NOT NULL CHECK (capture_quality_score BETWEEN 0 AND 100),
  capture_quality_brightness REAL,
  capture_quality_evenness REAL,
  capture_quality_sharpness REAL,
  capture_quality_face_detected INTEGER NOT NULL DEFAULT 0,
  capture_quality_face_frontality REAL,
  capture_quality_resolution INTEGER,
  capture_quality_rejected INTEGER NOT NULL DEFAULT 0,
  capture_quality_reasons TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_captured ON sessions(user_id, captured_at DESC);

CREATE TABLE IF NOT EXISTS metric_readings (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  metric_key TEXT NOT NULL CHECK (metric_key IN ('fine_lines','laxity','hyperpigmentation','vascularity','symmetry','hairline')),
  score INTEGER CHECK (score IS NULL OR score BETWEEN 0 AND 100),
  category TEXT,
  percentile REAL CHECK (percentile IS NULL OR percentile BETWEEN 0 AND 100),
  confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  label TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (session_id, metric_key)
);
CREATE INDEX IF NOT EXISTS idx_metric_readings_session ON metric_readings(session_id);
CREATE INDEX IF NOT EXISTS idx_metric_readings_metric  ON metric_readings(metric_key);

CREATE TABLE IF NOT EXISTS reference_population (
  id TEXT PRIMARY KEY,
  fitzpatrick_band TEXT NOT NULL CHECK (fitzpatrick_band IN ('I','II','III','IV','V','VI')),
  age_band TEXT NOT NULL CHECK (age_band IN ('18-25','26-35','36-45','46-55','56-65','66+')),
  gender_presentation TEXT NOT NULL,
  fine_lines_score        INTEGER NOT NULL CHECK (fine_lines_score        BETWEEN 0 AND 100),
  laxity_score            INTEGER NOT NULL CHECK (laxity_score            BETWEEN 0 AND 100),
  hyperpigmentation_score INTEGER NOT NULL CHECK (hyperpigmentation_score BETWEEN 0 AND 100),
  vascularity_score       INTEGER NOT NULL CHECK (vascularity_score       BETWEEN 0 AND 100),
  symmetry_score          INTEGER NOT NULL CHECK (symmetry_score          BETWEEN 0 AND 100),
  hairline_score          INTEGER NOT NULL CHECK (hairline_score          BETWEEN 0 AND 100),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_refpop_fitz_age ON reference_population(fitzpatrick_band, age_band);

CREATE TABLE IF NOT EXISTS recommendations (
  id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  model TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_recommendations_session ON recommendations(session_id);
