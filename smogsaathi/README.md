# SmogSaathi

Decision system for daily air-pollution choices: a deterministic, versioned
rule engine decides what the data means; Gemini only explains it (English and
Hindi). Implements the P0 scope of `SmogSaathi – Software Requirements
Specification.md` (sections 4.1–4.5, FR-112).

## What is built (P0)

- **Station-aware dashboard**: nearest official station, distance, observation
  time (IST), AQI + category + dominant pollutant, PM2.5/PM10, weather,
  not-personal-exposure notice, official AQI colours.
- **Data reliability**: Reliable / Delayed / Incomplete / Unavailable per
  SRS 8.1; plausibility checks flag and exclude bad values (never correct
  them); cached readings age into Delayed; Unavailable suppresses all numeric
  advice; nothing is ever interpolated or AI-generated (FR-026).
- **CPCB AQI calculator** (fallback): breakpoint interpolation, max sub-index,
  always labelled `computed` (SRS 8.2).
- **Recommendation engine**: append-only versioned guidance rules with
  citations; every recommendation carries rule ID, version, source and data
  timestamp; every decision is logged (FR-112).
- **AI assistant**: Gemini explains structured rule output plus retrieved
  curated guidance passages (FR-033, tag-based retrieval over a cited corpus;
  pgvector can replace it later). Medical questions get a fixed
  professional-care redirect before any location requirement (FR-034);
  non-Reliable data is disclosed first (FR-035); AI output is validated for
  numbers, station names and forbidden medical/forecast claims, with template
  fallback on any mismatch (FR-037, SRS 8.3 step 5); per-IP and per-user rate
  limiting and input caps (NFR-010). Without a Gemini key everything works on
  deterministic template text.
- **Daily planner**: hour-by-hour plan from the saved routine, conflicts
  flagged with alternatives, data timestamp per item, explicit
  current-reading-for-all-hours assumption (no forecast in P0).
- **Privacy**: anonymous use via a client UUID; explicit consent before any
  profile storage; coarse (rounded) location only; export and immediate delete
  (FR-001/003/004, DR-007/008).
- **Admin health endpoint**: ingestion runs, per-station status counts
  (token-protected).
- **Frontend**: React + Tailwind PWA, mobile-first, full English/Hindi UI,
  onboarding in at most 3 screens, accessibility labels, colour never the only
  signal.

Deliberately not built (SRS gates): voice, forecast/early warnings, indoor
advisor, simulator, exposure-aware alternatives, impact tracker, community
features (P1/P2). Email/Google sign-up is deferred: accounts are anonymous
client IDs until Supabase Auth is configured.

## Run locally (no Docker)

Backend (Python 3.11+):

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp env.example .env          # optional; defaults work offline
uvicorn app.main:app --reload
```

Frontend (Node 20+):

```bash
cd frontend
npm install
npm run dev                  # http://localhost:5173
```

Default `SMOG_DATA_PROVIDER=fixture` replays a recorded Delhi-NCR sample
(labelled `fixture` in the UI) so the whole app works offline, including one
Delayed and one Incomplete station for testing. Set `SMOG_DATA_PROVIDER=openaq`
plus `SMOG_OPENAQ_API_KEY` for live OpenAQ ingestion (computed AQI, Open-Meteo
weather). Set `SMOG_GEMINI_API_KEY` to enable Gemini explanations.

## Run with Docker (NFR-020)

```bash
docker compose up --build
# web http://localhost:8080, api http://localhost:8000
```

Starts PostgreSQL, API, ingestion worker (every 15 min) and the nginx-served
client. In production, point `SMOG_DATABASE_URL` at Supabase/PostgreSQL and set
secrets in the host's secret store.

## Deploy to Vercel (services mode)

The repository root (the directory containing `smogsaathi/`) holds a
`vercel.json` that deploys one project with two services:

- **backend** — `smogsaathi/backend`, FastAPI framework, ASGI entrypoint
  `backend/api/index.py`. Public at `/v1/*` and `/healthz`.
- **frontend** — `smogsaathi/frontend`, Vite framework. Public at `/` with an
  SPA fallback declared in the service's own `rewrites` (services mode ignores
  standalone `frontend/vercel.json`).

No service bindings are needed: the client calls `/v1` same-origin (production
builds default to same-origin; only `vite dev` targets `localhost:8000`), and
the backend calls no other service. Vercel Cron calls
`GET /v1/admin/cron/ingest` daily at 00:00 UTC (Hobby plan limit), replacing
the worker scheduler. For the 15-minute freshness target (NFR-004), upgrade to
Pro and set `schedule` to `*/15 * * * *`, or point a free external scheduler
(e.g. cron-job.org) at the same endpoint with the `CRON_SECRET` bearer token.
Stale readings are labelled Delayed by design, so daily ingestion degrades
gracefully.

Steps:

1. Import the repository with Root Directory `./` (the directory containing
   `vercel.json`). The Services preset picks up both services automatically.
2. Set environment variables:
   - **Supabase integration (recommended)**: connect Supabase with prefix
     `SMOG_`. The backend auto-detects `SMOG_POSTGRES_URL` (pooled, with
     prepared statements disabled for pgbouncer) and falls back to
     `SMOG_POSTGRES_URL_NON_POOLING`. The other injected vars
     (`SMOG_SUPABASE_URL`, keys, `NEXT_PUBLIC_*`) are unused by this app.
   - `SMOG_DATABASE_URL` — manual alternative
     (`postgresql+psycopg://...`); takes precedence over the integration vars.
     Without any database var the demo uses ephemeral per-instance SQLite in
     `/tmp`: data resets on cold starts.
   - `CRON_SECRET` — Vercel sends it as a bearer token to the cron endpoint.
   - `SMOG_ADMIN_TOKEN` — **required in production**: startup fails on Vercel
     while it is still the `dev-admin` default. Also used for manual ingestion.
   - For 15-minute ingestion on Hobby: enable the GitHub Actions workflow
     `.github/workflows/ingest.yml` with repository secret `CRON_SECRET` and
     variable `APP_URL` (your deployment origin).
   - Optional: `SMOG_DATA_PROVIDER=openaq`, `SMOG_OPENAQ_API_KEY`,
     `SMOG_GEMINI_API_KEY`.
3. Deploy. No CORS or `VITE_API_URL` setting is needed.

Serverless notes: the background scheduler is disabled automatically when
`VERCEL=1`; fixture data is re-seeded on cold start when the DB is empty; the
rate limiter is per-instance (use Redis for strict global limits).

## Test

```bash
cd backend
pytest            # 145 tests: AQI, reliability, rules, planner, Gemini guards, API, Vercel
cd ../frontend
npm test          # 28 tests: i18n parity, provider, AQI helpers, formatting, error banners
npm run build
```

## Layout

```
backend/app/
  aqi.py           CPCB breakpoint AQI (pure)
  reliability.py   status + plausibility rules (pure)
  rules.py         versioned rule seed + deterministic engine
  context.py       validated context builder (nearest station, weather)
  planner.py       daily plan (pure)
  gemini.py        guarded Gemini explanation + number validator + fallback
  ingestion.py     fixture/OpenAQ providers, retries, 15-min scheduler
  routers/         air, insights, assistant, profile, plan, admin
  text.py          reviewed en/hi precaution text catalogue
frontend/src/      screens, components, i18n (en/hi), API client
```

## Engineering gates

- Ruff (lint + format) and mypy (26 files, 0 issues) on the backend; ESLint +
  Prettier + PropTypes on the frontend; Vitest for frontend unit tests.
- Hash-pinned lockfiles: `backend/requirements.lock` (runtime, used by the
  non-root Docker image with HEALTHCHECK) and `requirements-dev.lock`.
- `.github/workflows/ci.yml` enforces ruff, ruff format, mypy, pytest, Prettier,
  ESLint, Vitest and the production build on every push and PR.

## Known tradeoffs and open items

- Local default DB is SQLite for zero-setup runs; compose and production use
  PostgreSQL. One platform in production, per SRS 2.4.
- CPCB programmatic access is unverified (SRS 10.3); OpenAQ is the implemented
  source with computed AQI. No CPCB provider exists yet.
- Rate limiter and cache are in-process (single instance); use Redis when
  scaling out.
- Row-level security, HTTPS and 90-day log retention jobs are deployment
  concerns not implemented in this pass.
- docker-compose is provided but was not executed in the build environment
  (no Docker available); `pytest` and `npm run build` are the verified gates.
- Guidance text is adapted from the cited advisories and needs the mentor
  review required by SRS 8.4 before real users rely on it.
- Computed AQI uses OpenAQ latest values, which may not be full CPCB 24-hour
  averages; values are labelled `computed` and Incomplete readings get no
  computed AQI. Full averaging-period coverage metadata is a known limitation.
- Production hardening still open: Alembic migrations, Supabase RLS policies,
  Redis-backed global rate limits, load/accessibility test evidence.
