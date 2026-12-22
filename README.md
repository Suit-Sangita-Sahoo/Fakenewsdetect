# ClearSignal — AI Fake News & Claim Fact-Checker

ClearSignal helps people pause before sharing viral claims. Readers can submit a news article, social post, or forwarded message and inspect the factual claims, retrieved evidence, language signals, and limits behind an AI-assisted assessment. The goal is to make evidence easier to inspect, not to replace a reader’s judgment.

## Live URL

**Not deployed yet.** Planned production URL: `https://your-vercel-project.vercel.app` (replace this placeholder after deployment).

## Team

Replace these placeholders with the team’s actual details before submission.

| Name | GitHub handle | Modules / contribution |
| --- | --- | --- |
| `<name>` | `@<handle>` | `<module or contribution>` |
| `<name>` | `@<handle>` | `<module or contribution>` |
| `<name>` | `@<handle>` | `<module or contribution>` |

## What exists today

- Account signup, login, logout, and a current-user endpoint. Sessions use a signed JWT in an HttpOnly cookie.
- Authenticated article/post analysis. Gemini extracts up to five factual claims; the backend retrieves Google Fact Check Tools and English Wikipedia results; a second model call judges claims from retrieved evidence.
- Related NewsData.io coverage for extracted claims, with article links, publisher, date, and descriptions. News coverage is treated as context, never as proof by itself.
- An authenticated Trending News page with category filters and headline-to-analysis handoff. The free NewsData.io plan may delay articles by 12 hours.
- Evidence-backed verdicts, language signals (bias, clickbait, emotional manipulation, and possible fallacies), a Python-computed credibility score, and verification tips.
- PNG/JPG screenshot text extraction, followed by an editable text step before analysis.
- Private saved reports, report history with search/filter/delete, and a dashboard with totals and verdict distribution.

Explanation language selection, public share links, PDF downloads, and copy-reply generation are not implemented.

## Tech stack

- **Backend:** Python, FastAPI, Pydantic, Motor async MongoDB driver
- **Frontend:** React, Vite, Tailwind CSS, Framer Motion
- **AI:** Gemini through Google’s `google-genai` Python SDK; model configured by `GEMINI_MODEL`
- **Evidence:** Google Fact Check Tools API, Wikipedia API, and NewsData.io
- **Hosting:** Render backend, Vercel frontend with same-origin API rewrites

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|same-origin /api/*| V[Vercel static frontend + rewrite]
  V -->|HTTPS, proxy secret, visitor IP| R[Render FastAPI]
  R -->|users, private reports, news cache| M[(MongoDB Atlas)]
  R --> G[Gemini API]
  R --> F[Google Fact Check Tools]
  R --> W[Wikipedia API]
  R --> N[NewsData.io]
```

Vercel keeps browser requests on the frontend origin so the backend-managed cookie is sent to `/api/*`. Vercel overwrites the visitor `X-Forwarded-For` value; the backend trusts that value only after a shared proxy secret authenticates the Vercel request. Direct `/api/*` calls to Render are rejected in production.

## AI-assisted development

This project uses AI-assisted development under the project’s coding and security instructions. Read [`skills/SKILL.md`](skills/SKILL.md) before contributing, and review [`skills/security-review.md`](skills/security-review.md) for the security checklist and latest audit notes. AI output is treated as untrusted and constrained by application schemas; retrieved source URLs come from the retrieval layer.

## Local setup

Requirements: Python 3.11+ and Node.js 20.19+ (or 22.12+), with access to MongoDB Atlas or a local MongoDB instance.

1. Copy `.env.example` to `.env` and fill in `MONGODB_URI`, a random `JWT_SECRET` of at least 32 characters, `GEMINI_API_KEY`, `FACTCHECK_API_KEY`, and `NEWSDATA_API_KEY`.
2. Keep `FRONTEND_URL=http://localhost:5173`, `AUTH_COOKIE_SECURE=false`, and `REQUIRE_PROXY_AUTH=false` for local HTTP. Leave `ORIGIN_PROXY_SECRET` empty locally.
3. From the repository root, install and run the backend:

   ```sh
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   python -m pip install -r src/backend/requirements.txt
   uvicorn src.backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

4. In a second terminal, install and run the frontend:

   ```sh
   cd src/frontend
   npm install
   npm run dev
   ```

5. Open `http://localhost:5173`. Vite proxies `/api/*` to the local backend. The backend health endpoint is `http://127.0.0.1:8000/health`.

The Vite scripts call Vite through Node directly so `npm run dev` also works from Windows paths containing `&`.

Run the backend tests from the repository root with `pytest src/backend/tests`.

## Deploy

See the [step-by-step deployment guide](docs/deployment.md). Render configuration is in [`render.yaml`](render.yaml); Vercel configuration is in [`src/frontend/vercel.json`](src/frontend/vercel.json). Create the Vercel project with `src/frontend` as its Root Directory. The Render service name in both configs is `clearsignal-api`; if Render requires a different available service name, update the Vercel destination to match.

## Limitations

AI can make mistakes, miss context, and misread images. Evidence sources may be incomplete, outdated, or irrelevant to a specific claim. Wikipedia is a reference source, not a primary source. A verdict and score are evidence-informed aids, not a proof of truth or a publisher-quality rating. Read the cited sources before relying on a result.

## Screenshots

Screenshots of the actual deployed interface belong in [`docs/screenshots/`](docs/screenshots/). The app has not been deployed in this workspace, and frontend dependencies are not installed, so production screenshots have not yet been captured. Do not use the landing page’s illustrative preview as evidence of a completed AI analysis.
