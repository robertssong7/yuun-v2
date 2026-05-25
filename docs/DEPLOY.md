# Yuun v2 — Deploy Notes

Personal pilot. Single user. Token-gated. **Not a public deployment.**

## What's live in CP12

The autonomous build doesn't have Vercel / Railway tokens in its environment,
so the manifest's preferred targets (Vercel + Railway) require a one-time
manual step to actually deploy. To still produce a *live, gated, reachable*
URL for the pilot today, the build uses **Cloudflare quick tunnels** over
the two locally-running servers. Both URLs are token-gated by the backend's
bearer-token middleware (same `PILOT_ACCESS_TOKEN`).

The live URLs are printed at the bottom of `docs/build-log.md` under CP12.
They are ephemeral and tied to the dev machine being online.

## Promoting to permanent infra

### Backend → Railway

1. Push the repo to GitHub.
2. Create a Railway project, point it at the repo, choose `backend/Dockerfile`.
3. Set environment variables on the service:
   - `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_ANON_KEY`
   - `TOKENROUTER_API_KEY`
   - `PILOT_ACCESS_TOKEN` (use the same one the frontend was built with)
   - `CORS_ORIGINS=https://<your-vercel-url>`
   - Optional: `DATABASE_URL` (when you add Supabase Postgres or any PG)
4. Deploy. Verify `GET /api/health` returns `{ok: true, llm_enabled: true}`.

The healthcheck path is `/api/health`; Railway will read this from
`backend/railway.json`.

### Frontend → Vercel

1. Push the repo to GitHub.
2. Create a Vercel project pointed at `frontend/`.
3. Environment variables on the project (mark all as **Production**):
   - `NEXT_PUBLIC_API_BASE_URL=https://<your-railway-backend-url>`
   - `NEXT_PUBLIC_PILOT_ACCESS_TOKEN=<your-token>`
   - `NEXT_PUBLIC_SUPABASE_URL=https://<project>.supabase.co`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon-jwt>`
4. Deploy. Verify `/` renders the token gate at the new URL.
5. Update Railway's `CORS_ORIGINS` to include the final Vercel URL.

### Supabase schema

The migration in `backend/migrations/0001_init.sql` is **idempotent** —
paste it into the Supabase SQL editor for the v2 project once. After
that, set `DATABASE_URL` in Railway env to point the backend at Supabase
instead of the bundled SQLite (a thin DB switch in `app/db.py` is the
next step if you choose to make this change).

### Why the live build runs SQLite first

The four-secret budget (SUPABASE_URL / SUPABASE_SERVICE_KEY /
SUPABASE_ANON_KEY / TOKENROUTER_API_KEY) doesn't include a DB password or
a Management-API PAT, which means autonomous DDL on Supabase isn't
possible from this build. SQLite at `data/yuun.db` mirrors the canonical
schema and is fully usable for a single-user pilot. Switching to Supabase
Postgres later is purely an env-var change + a one-time SQL paste.
