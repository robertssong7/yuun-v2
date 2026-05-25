-- Yuun v2 — initial schema.
-- Idempotent: safe to run multiple times.
-- Target: Supabase Postgres (v14+). Uses pgcrypto for gen_random_uuid().

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------------
-- Pilot user (single user — token-gated pilot, no auth system)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pilot_user (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  display_name TEXT,
  fitzpatrick_band TEXT CHECK (fitzpatrick_band IN ('I','II','III','IV','V','VI')),
  age_band TEXT CHECK (age_band IN ('18-25','26-35','36-45','46-55','56-65','66+')),
  gender_presentation TEXT,
  onboarding_complete BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Scan sessions (one per capture)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES pilot_user(id) ON DELETE CASCADE,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  image_storage_path TEXT,

  -- Capture-quality gate (Section 6 of build manifest)
  capture_quality_score INTEGER NOT NULL CHECK (capture_quality_score BETWEEN 0 AND 100),
  capture_quality_brightness NUMERIC,
  capture_quality_evenness NUMERIC,
  capture_quality_sharpness NUMERIC,
  capture_quality_face_detected BOOLEAN NOT NULL DEFAULT FALSE,
  capture_quality_face_frontality NUMERIC,
  capture_quality_resolution INTEGER,
  capture_quality_rejected BOOLEAN NOT NULL DEFAULT FALSE,
  capture_quality_reasons TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[]
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_captured
  ON sessions(user_id, captured_at DESC);

-- ---------------------------------------------------------------------------
-- Per-metric reading per session — exactly six rows per accepted session
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS metric_readings (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  metric_key TEXT NOT NULL CHECK (metric_key IN (
    'fine_lines',
    'laxity',
    'hyperpigmentation',
    'vascularity',
    'symmetry',
    'hairline'
  )),
  score INTEGER CHECK (score IS NULL OR score BETWEEN 0 AND 100),
  category TEXT,
  percentile NUMERIC CHECK (percentile IS NULL OR percentile BETWEEN 0 AND 100),
  confidence NUMERIC NOT NULL CHECK (confidence BETWEEN 0 AND 1),
  label TEXT NOT NULL,
  detail JSONB NOT NULL DEFAULT '{}'::JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (session_id, metric_key)
);

CREATE INDEX IF NOT EXISTS idx_metric_readings_session ON metric_readings(session_id);
CREATE INDEX IF NOT EXISTS idx_metric_readings_metric  ON metric_readings(metric_key);

-- ---------------------------------------------------------------------------
-- Synthetic reference population (10,000 rows seeded in CP4)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reference_population (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  fitzpatrick_band TEXT NOT NULL CHECK (fitzpatrick_band IN ('I','II','III','IV','V','VI')),
  age_band TEXT NOT NULL CHECK (age_band IN ('18-25','26-35','36-45','46-55','56-65','66+')),
  gender_presentation TEXT NOT NULL,
  fine_lines_score        INTEGER NOT NULL CHECK (fine_lines_score        BETWEEN 0 AND 100),
  laxity_score            INTEGER NOT NULL CHECK (laxity_score            BETWEEN 0 AND 100),
  hyperpigmentation_score INTEGER NOT NULL CHECK (hyperpigmentation_score BETWEEN 0 AND 100),
  vascularity_score       INTEGER NOT NULL CHECK (vascularity_score       BETWEEN 0 AND 100),
  symmetry_score          INTEGER NOT NULL CHECK (symmetry_score          BETWEEN 0 AND 100),
  hairline_score          INTEGER NOT NULL CHECK (hairline_score          BETWEEN 0 AND 100),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_refpop_fitz_age
  ON reference_population(fitzpatrick_band, age_band);

-- ---------------------------------------------------------------------------
-- Wellness-recommendation text per session (CP7)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  model TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_recommendations_session ON recommendations(session_id);
