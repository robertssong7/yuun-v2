═══════════════════════════════════════════════════════════════
YUUN (윤) — MVP v2 BUILD MANIFEST
Claude Code Autonomous Execution | Phase 0 Personal Pilot
Separate codebase, separate deployment. NOT a fork of v1.
═══════════════════════════════════════════════════════════════

RUN THIS BUILD ON CLAUDE OPUS 4.7.
This is a long-horizon, multi-stage autonomous build. Use the
strongest available coding model. If an Opus-advisor /
Sonnet-executor mode is available, use it: Opus plans and
reviews checkpoints, Sonnet executes stage work. Do not run
this build on a Haiku-class model.

OPERATING DIRECTIVES — READ FIRST
───────────────────────────────────────────────────────────────
You operate in fully autonomous mode. Do not ask for permission.
Do not pause for confirmation. Do not present options and wait.
Make the best technical decision, execute it, verify it against
that stage's checkpoint, and continue. Run caffeinated.

At every checkpoint you must self-correct: if the checkpoint
fails, diagnose, fix, and re-verify before advancing. Never
advance past a failed checkpoint. Log every checkpoint result
(PASS/FAIL + notes) to docs/build-log.md.

This is a personal pilot — not public, not clinical, not
regulated. One user tests it on their own skin. Build for
correctness, not scale.

SCIENTIFIC POSTURE — NON-NEGOTIABLE:
This product is methodologically grounded but NOT clinically
validated and NOT a diagnostic device. Every metric must be
implemented with a named, established computer-vision or
image-science method (specified in Section 4). The product
must NEVER use the words "diagnose," "diagnosis," "clinical,"
"proven," "medical," "treat," or "detect disease" in any UI
copy, recommendation, or output. It estimates and tracks
visible skin features over time. It is a wellness and
self-tracking tool. Honesty about uncertainty is a feature.

This is YUUN v2: a clean-room build in a new repo at a new URL.
Do not import or assume any v1 code. v2 differs from v1 in
exactly THREE ways — metrics (Section 4), capture illumination
(Section 5), and a confidence/quality layer (Section 6).
Everything else matches v1's locked spec (Section 7).

═══════════════════════════════════════════════════════════════
SECTION 1 — WHAT YOU ARE BUILDING
═══════════════════════════════════════════════════════════════

Yuun (윤) is an AI-powered skin health analysis web application.
The name derives from the Korean word for skin radiance.

v2 MVP scope — exactly this, nothing more:
  - Web app with camera capture and photo upload
  - Rule-based / classical-CV skin analysis (no ML training)
  - NEW v2 six-metric set (Section 4) — slow-moving, visually
    stable features only
  - NEW v2 capture-time screen illumination (Section 5)
  - NEW v2 per-metric confidence + capture-quality gate (Sec 6)
  - Text-only AI skin wellness recommendations (no audio)
  - 10,000 synthetic skin profiles in Supabase as reference
    population, regenerated for the v2 metric schema
  - Whoop-inspired UI: dark background, color-graded scores,
    large numerals, ring/arc metric displays
  - Onboarding flow and design workflow IDENTICAL to v1
  - Single-user pilot (token-gated, no auth system)
  - Session history with trend visualization
  - Deployable: Vercel (frontend) + Railway (backend)
  - docs/METHODS.md documenting the basis of every metric

NOT in scope: audio/voice/TTS; custom ML training; hardware
mirror; wearables; multi-user auth or public access; FDA
features.

═══════════════════════════════════════════════════════════════
SECTION 2 — TECH STACK (LOCKED — DO NOT DEVIATE)
═══════════════════════════════════════════════════════════════

Frontend:   Next.js 14 (App Router), TypeScript, Tailwind CSS
Backend:    FastAPI (Python 3.11), Uvicorn
Database:   Supabase (PostgreSQL + Storage)
CV Engine:  OpenCV + MediaPipe (Face Mesh) + InsightFace +
            DeepFace + scikit-image + NumPy
LLM:        TokenRouter (OpenAI-compatible)
            Base URL: https://api.tokenrouter.com/v1
            SDK: openai Python package only
            Model: anthropic/claude-sonnet-4-6
Audio:      None — text responses only
Pkg mgr:    pnpm (frontend) | pip + requirements.txt (backend)

Repository structure (inside yuun-v2/):
  frontend/   backend/   data/   docs/   .gitignore   README.md

═══════════════════════════════════════════════════════════════
SECTION 3 — ENVIRONMENT & SECRETS
═══════════════════════════════════════════════════════════════

Create .env files from shell environment variables. Never
prompt. Never hardcode a secret. Commit only .env.example with
placeholders + descriptions. All .env files gitignored at root.

Required: SUPABASE_URL, SUPABASE_SERVICE_KEY, SUPABASE_ANON_KEY,
TOKENROUTER_API_KEY, PILOT_ACCESS_TOKEN.
  - SUPABASE_URL missing → halt and log.
  - TOKENROUTER_API_KEY missing → build proceeds, runtime LLM
    calls fail, log a prominent warning.
  - PILOT_ACCESS_TOKEN missing → generate one, write it to
    docs/build-log.md, continue.

═══════════════════════════════════════════════════════════════
SECTION 4 — v2 CHANGE #1: METRIC SET (with scientific basis)
═══════════════════════════════════════════════════════════════

v1 tracked redness, dryness, hydration. REMOVED in v2: those
features vary heavily with lighting and camera day-to-day and
are unreliable for trend tracking on an uncontrolled home
camera. v2 tracks only slow-moving, visually stable features.

Implement exactly these six metrics. Each MUST use the named
method. Each returns: score 0–100, percentile vs. the synthetic
reference population, a confidence value 0–1 (Section 6), and a
plain-language non-diagnostic string. Document each in
docs/METHODS.md with its method and known limitations.

  1. FINE LINES & WRINKLES
     Method: texture/edge analysis (Gabor filter bank +
     Frangi/ridge filtering from scikit-image) on periorbital,
     forehead, and nasolabial regions defined by MediaPipe Face
     Mesh landmarks. Score = normalized ridge density per region.

  2. SKIN LAXITY / SAGGING
     Method: geometric analysis of MediaPipe Face Mesh
     landmarks along jawline and mid-face contours; track
     deviation from the user's own baseline geometry over time.

  3. HYPERPIGMENTATION / DARK SPOTS
     Method: convert to CIELAB color space; identify discrete
     regions with significant L*/b* deviation from local
     surrounding skin. EXCLUDE redness/erythema entirely —
     tonal (dark spot) only, never chromatic (red).

  4. FACIAL VASCULARITY (visible veins)
     Method: vessel-enhancement filtering (Frangi vesselness)
     + Hough line/curve detection for spider/varicose veins.
     Report as graded categories: not prominent / mild /
     prominent — leaning binary, not a false-precision number.

  5. FACIAL SYMMETRY & PROPORTION
     Method: midline-reflection symmetry on MediaPipe Face Mesh
     landmarks; left/right landmark-distance deltas plus
     classical facial proportion ratios.

  6. HAIRLINE / HAIR DENSITY
     Method: hairline boundary segmentation at the frame edge +
     density estimation via texture analysis; track recession/
     thinning vs. baseline. Mark EXPERIMENTAL in UI and METHODS
     — hardest to make reliable rule-based; do not overstate.

The dashboard frames meaningful change over WEEKS / 90 DAYS,
never "today vs. yesterday." The 90-day trend is the headline,
not a daily delta. This mirrors how clinical aesthetic practice
uses a baseline scan and a 90-day re-scan to read trends.

Regenerate the 10,000-profile synthetic dataset on this
six-metric schema. Distribution must span Fitzpatrick I–VI
EVENLY, age bands 18–66+, balanced gender presentation. Every
metric's scoring must behave sensibly across all six Fitzpatrick
types — no metric calibrated only for lighter skin. Log
per-Fitzpatrick score distributions to docs/build-log.md as a
fairness check; if any metric's distribution diverges sharply
by Fitzpatrick type, flag it as a calibration bug and fix it.

═══════════════════════════════════════════════════════════════
SECTION 5 — v2 CHANGE #2: CAPTURE-TIME SCREEN ILLUMINATION
═══════════════════════════════════════════════════════════════

GOAL: standardize and improve lighting on the user's face at
the moment of capture using the screen as a light source.

This is a true capture-time flash, NOT a static white site:
  - On scan initiation, the ENTIRE viewport transitions to
    maximum-brightness white (#FFFFFF), filling every edge
    around the camera viewfinder.
  - Hold white through a short countdown (3s) so screen light
    stabilizes on the face, then capture.
  - The viewfinder stays visible (small, centered) for framing.
  - Request a brightness boost where the browser allows
    (Screen Wake Lock + max CSS luminance); degrade gracefully.
  - After capture, return to the standard dark Whoop-style UI.
  - Show a one-line tip during the white state: face a window
    or light source, hold still.
The white state applies ONLY during active capture. Do not
make the rest of the site white.

═══════════════════════════════════════════════════════════════
SECTION 6 — v2 CHANGE #3: CONFIDENCE & CAPTURE-QUALITY LAYER
═══════════════════════════════════════════════════════════════

This layer is what makes v2 honest and credible. Build it.

CAPTURE-QUALITY GATE (runs the instant a photo is taken):
  Score the image on: brightness/exposure adequacy, even
  lighting (low shadow variance across the face), face
  detected and roughly frontal, sharpness (low blur), adequate
  resolution. Combine into a 0–100 capture-quality score.
  - If quality is too low: do NOT silently score. Tell the
    user what was wrong (too dark, uneven light, blurry, face
    not centered) and let them retake.
  - Store the capture-quality score with every session.

PER-METRIC CONFIDENCE (0–1):
  Each of the six metrics returns a confidence value derived
  from capture quality + how well that metric's facial region
  was resolved. The dashboard MUST visibly show low-confidence
  metrics as low-confidence (muted styling + a short reason).
  Never present a low-confidence reading as if it were precise.

TREND HONESTY:
  Trend charts must visually distinguish high- vs.
  low-confidence sessions (e.g. faded points) so a noisy
  reading never looks like a real change in the user's skin.

This directly addresses the core expert critique: an
uncontrolled home camera cannot guarantee accuracy, so the
product must MEASURE and DISCLOSE its own reliability rather
than emit false precision.

═══════════════════════════════════════════════════════════════
SECTION 7 — UNCHANGED FROM v1 (DO NOT REDESIGN)
═══════════════════════════════════════════════════════════════

Keep IDENTICAL to v1: onboarding flow (every step, copy tone,
sequence); overall design workflow and navigation; Whoop-style
visual system (dark bg, color-graded scores, large numerals,
ring/arc displays); session history + trend patterns;
single-user token-gated pilot model. If a v1 detail is not
specified here, rebuild it to match the v1 description above.
Do not invent a new design language.

═══════════════════════════════════════════════════════════════
SECTION 8 — BUILD ORDER (DO NOT JUMP AHEAD)
═══════════════════════════════════════════════════════════════

Log each stage to docs/build-log.md with a CHECKPOINT line.

  1. Repo scaffold + .gitignore + .env.example + README.
     CHECKPOINT: tree matches Section 2.
  2. docs/METHODS.md drafted: the six metrics, their methods,
     limitations, and the non-diagnostic posture.
     CHECKPOINT: every metric has a method + limitation noted.
  3. Supabase schema: six metrics + confidence + capture-
     quality + sessions. CHECKPOINT: migrations apply clean.
  4. Synthetic data pipeline: 10,000 profiles on v2 schema,
     Fitzpatrick I–VI balanced. CHECKPOINT: row count + per-
     Fitzpatrick distribution logged and balanced.
  5. Backend: capture-quality gate (Section 6).
     CHECKPOINT: rejects a dark/blurry test image with reasons.
  6. Backend: six rule-based metric functions + per-metric
     confidence. CHECKPOINT: each returns score + percentile +
     confidence + plain-language non-diagnostic string.
  7. Backend: TokenRouter wellness-recommendation endpoint.
     CHECKPOINT: returns text; zero forbidden words (Section 0).
  8. Frontend: onboarding flow identical to v1.
     CHECKPOINT: flow runs end to end.
  9. Frontend: capture screen with Section 5 white-flash + the
     Section 6 quality gate UI. CHECKPOINT: viewport goes full
     white on capture; low-quality capture prompts a retake.
 10. Frontend: dashboard — six metric rings/arcs, confidence
     styling, 90-day trend framing. CHECKPOINT: all six render;
     low-confidence metrics visibly muted.
 11. Frontend: session history + trend views with confidence-
     aware points. CHECKPOINT: prior sessions chart correctly.
 12. Deploy: Vercel + Railway, token-gated, new URL distinct
     from v1. CHECKPOINT: live URL loads, gated, full scan works.

═══════════════════════════════════════════════════════════════
SECTION 9 — DEFINITION OF DONE
═══════════════════════════════════════════════════════════════

  - Live token-gated URL, distinct from v1.
  - Full pilot run works: onboarding → white-flash capture →
    quality gate → six-metric scored dashboard with confidence
    → saved session → confidence-aware trend view.
  - All six v2 metrics return score + percentile + confidence +
    plain-language non-diagnostic string.
  - Capture-quality gate rejects bad images with clear reasons.
  - No redness/dryness/hydration anywhere in code or UI.
  - No forbidden words (Section 0) anywhere in code or copy —
    grep the repo to confirm and log the result.
  - docs/METHODS.md complete; per-Fitzpatrick fairness check
    logged.
  - No secrets committed; .env.example present.
  - docs/build-log.md has a PASS line for all 12 checkpoints.
═══════════════════════════════════════════════════════════════

───────────────────────────────────────────────────────────────
APPENDIX A — ENVIRONMENT-SPECIFIC BUILD NOTES (machine: Robert)
───────────────────────────────────────────────────────────────
GIT: The Homebrew git on this machine is broken (dyld
_curl_global_trace symbol error, git-remote-https signal 6).
ALL git operations in this build MUST use /usr/bin/git
explicitly (Apple system git). Never call bare `git`.

V1 SAFETY: v1 lives at ~/projects/yuun-mirror, frozen at tag
v1-pilot-frozen, with a local copy at
~/projects/yuun-v1-backup-YYYY-MM-DD. Do NOT read from, import
from, write to, or otherwise touch v1. v2 is a clean-room build.

SUPABASE ISOLATION: v2 MUST use its own separate Supabase
project, distinct from v1's. Never run migrations or data
generation against v1's Supabase project.
───────────────────────────────────────────────────────────────
