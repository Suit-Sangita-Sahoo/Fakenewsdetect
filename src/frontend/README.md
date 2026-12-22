# ClearSignal frontend

React + Vite single-page app using Tailwind CSS and Framer Motion. API calls use relative `/api` paths with cookie credentials; the Vite dev server proxies `/api` to `http://127.0.0.1:8000`.

## Run locally

From this directory:

```sh
npm install
npm run dev
```

Run the FastAPI backend at port `8000` in a separate terminal. The API must allow the frontend origin `http://localhost:5173`.

The Vite scripts call Vite through Node directly so npm commands work from Windows paths containing `&`.

## Pages

- `/` — landing page
- `/signup`, `/login` — cookie-based authentication
- `/dashboard` — personal stats and verdict distribution
- `/analyze` — submit source text for analysis
- `/result/:reportId` — report with evidence, language flags, and tips
- `/history` — search, filter, open, and delete saved reports

Auth tokens remain in the backend-managed HttpOnly cookie. The frontend does not read or store tokens in browser storage.
