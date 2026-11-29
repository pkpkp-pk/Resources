# SmogSaathi frontend

SmogSaathi is a mobile-first React PWA for local air-quality guidance, an assistant, and a daily plan. It supports English and Hindi and uses the FastAPI contract under `/v1`.

## Run locally

```sh
npm install
npm run dev
```

Vite prints the local development URL. Create a production build with `npm run build`, then inspect it with `npm run preview`.

## API configuration

The app requests `http://localhost:8000` by default. To use another backend, set `VITE_API_URL` before starting or building:

```sh
VITE_API_URL=https://api.example.com npm run dev
```

Do not add a trailing `/v1`; the API client adds the versioned paths. The backend must allow the app origin and the `X-Client-Id` header. Recommendation and explanation text is supplied by the backend in the requested language.

The service worker is registered only for production builds. It caches the app shell and same-origin static assets, never API responses.
