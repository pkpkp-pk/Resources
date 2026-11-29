# SmogSaathi

SmogSaathi is a bilingual (English/Hindi) air-quality decision companion for Delhi-NCR. A deterministic, versioned rule engine turns station readings, weather, and an optional daily routine into cited precautions and plans; Gemini is used only to explain that structured guidance, with deterministic template fallback and grounding checks. The app labels delayed, incomplete, unavailable, fixture, and computed data rather than estimating missing measurements.

## Architecture

```text
React + Vite + Tailwind PWA (same-origin /v1 API)
                         |
                         v
              FastAPI + SQLAlchemy backend
               |          |             |
               v          v             v
       Supabase Postgres  OpenAQ     Gemini explanations
       readings, rules,   station     (optional, guarded)
       profiles, audits   readings
                          |
                          v
                     Open-Meteo weather
```

The backend computes fallback CPCB AQI, validates reliability, evaluates guidance rules, and audits recommendations. The frontend provides the dashboard, assistant, planner, onboarding, and privacy controls as an installable PWA.

## Quickstart

See [smogsaathi/README.md](smogsaathi/README.md) for local setup, fixture/live provider configuration, Docker Compose, environment variables, and detailed deployment instructions. In short, run the FastAPI app from `smogsaathi/backend` and the Vite dev server from `smogsaathi/frontend`; the default fixture provider works offline.

## Tests and quality checks

```bash
cd smogsaathi/backend
python -m pip install -r requirements-dev.txt
ruff check app tests
ruff format --check app tests
python -m pytest

cd ../frontend
npm ci
npm run lint
npm run format:check
npm run build
```

## Deployment

Deploy from the repository root in **Vercel services mode**. The root `vercel.json` defines separate FastAPI and Vite services, routes `/v1/*` and `/healthz` to the backend, and sends all other requests to the frontend. Use Supabase Postgres through the `SMOG_` environment variables described in the detailed guide. Vercel Cron triggers scheduled ingestion; the existing GitHub Actions ingestion workflow can provide more frequent updates. No service bindings or deployment routing changes are needed.
