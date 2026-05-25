# Yuun (윤) — v2

AI-powered skin self-tracking. Personal pilot. Single user, token-gated.

This is a **clean-room v2 build** — not a fork of v1. v2 differs from v1 in exactly three places:

1. **Metric set** — six slow-moving, visually stable features (see `docs/METHODS.md`). v1's redness / dryness / hydration are dropped because they vary too much with lighting and camera day-to-day.
2. **Capture-time screen illumination** — the full viewport flashes maximum-brightness white for a short countdown during capture, then captures. Standardizes face lighting using the screen as a light source.
3. **Confidence & capture-quality layer** — every capture is scored for quality (brightness, evenness, sharpness, face geometry). Every metric carries a confidence value. The dashboard visibly mutes low-confidence readings so noise never looks like a real change.

Everything else (onboarding, dark Whoop-style dashboard, session history, single-user token gate) matches v1.

## Scientific posture

Yuun is **methodologically grounded but not clinically validated and not a diagnostic device.** It estimates and tracks visible skin features over time using established computer-vision methods. It is a wellness and self-tracking tool. Honesty about uncertainty is a feature, not a bug.

## Stack

- **Frontend** — Next.js 14 (App Router) + TypeScript + Tailwind CSS, deployed to Vercel
- **Backend** — FastAPI (Python 3.11) + Uvicorn, deployed to Railway
- **Database** — Supabase (Postgres + Storage)
- **CV engine** — OpenCV + MediaPipe Face Mesh + InsightFace + DeepFace + scikit-image + NumPy
- **LLM** — TokenRouter (`https://api.tokenrouter.com/v1`, model `anthropic/claude-sonnet-4.6`) for text-only wellness recommendations

## Repo layout

```
frontend/   Next.js app
backend/    FastAPI app
data/       synthetic-profile generation scripts and outputs (gitignored)
docs/       METHODS.md, build-log.md
```

## Local dev

To run the v2 application locally against your live Supabase database, ensure the following four core environment variables are defined in your system environment or `.env` file:

* `SUPABASE_URL` — Your live Supabase Project URL (e.g. `https://itmrkxqjabqpsuysptod.supabase.co`).
* `SUPABASE_SERVICE_KEY` — Your Supabase Service Role API Key (required for admin bypass/writes).
* `TOKENROUTER_API_KEY` — Your TokenRouter API Key (for LLM recommendations).
* `PILOT_ACCESS_TOKEN` — Your token-gate bypass token (e.g. `TnszQ7NL8_9xB_m2GD1vvkPfm6_cr1nh`).

### 1. Run the Backend (FastAPI + Uvicorn)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Run the Frontend (Next.js)
```bash
cd frontend
pnpm install
pnpm dev
```
*(The frontend will automatically talk to the backend at `http://localhost:8000` via your local browser.)*


## Git

The Homebrew `git` on the build machine is broken (dyld `_curl_global_trace` symbol error). Use **`/usr/bin/git`** explicitly for every operation.

## v1

v1 lives at `~/projects/yuun-mirror`, frozen at tag `v1-pilot-frozen`. Do not read from, import from, or touch v1. v2 is a clean-room build with its own separate Supabase project and its own deployment URL.
