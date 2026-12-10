# Free deployment (no credit card)

Everything runs on free plans that need **no credit card**:

| Part | Where | Notes |
|---|---|---|
| Dashboard + landing (Next.js) | **Vercel** Hobby, project `sahla` (root `dashboard`) | Hobby is for personal/non-commercial use. Upgrade before selling. |
| Backend API (FastAPI) | **Vercel** Hobby, project `sahla-api` (root `backend`) | Serverless Python on Fluid compute; `QUEUE_BACKEND=background` |
| Database, Auth, Storage, Realtime | **Supabase** free | Pauses after a week idle; the keep-alive workflow prevents that |
| LLM + embeddings | **Gemini API** free tier | Rate-limited; automatic fallback model |

> Render's free plan now asks for card verification, so we don't use it. On any always-on container host, the backend's Dockerfile with `QUEUE_BACKEND=inline` runs the API and background jobs in one process.

## How background work runs on serverless
With `QUEUE_BACKEND=background`, the WhatsApp webhook and file uploads return right away. The job (agent reply, document ingestion) runs right after the response, inside the same function invocation (Starlette background tasks). `backend/vercel.json` gives it up to 60 seconds.

Duplicate webhook deliveries are dropped by the database (unique `wa_message_id`).

## 1. Connect Vercel to GitHub
Install the Vercel GitHub app on the `sahla` repository: <https://github.com/apps/vercel/installations/new>

## 2. Backend project (`sahla-api`)
- Import the repo and set **Root Directory** to `backend`. Vercel detects FastAPI (`app/main.py`).
- Environment variables: paste `.env`-style content in **Settings → Environment Variables → Import .env**:
  - `APP_ENV=production`, `QUEUE_BACKEND=background`, `STORAGE_BACKEND=supabase`, `EMBEDDINGS_PROVIDER=gemini`, `LLM_PROVIDER=gemini`
  - `CORS_ORIGIN_REGEX=^https://sahla[a-z0-9-]*\.vercel\.app$`
  - `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `GEMINI_API_KEY`, `FERNET_KEY`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`
- Migrations are **not** run on deploy. Run them from your machine when the schema changes:
  ```bash
  cd backend && uv run alembic upgrade head
  ```

## 3. Dashboard project (`sahla`)
- Root Directory: `dashboard`.
- Environment variables:
  - `NEXT_PUBLIC_SUPABASE_URL`
  - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`
  - `NEXT_PUBLIC_API_URL` = the backend URL (e.g. `https://sahla-api.vercel.app`)

## 4. Supabase Auth URLs
In Supabase, go to **Authentication → URL Configuration**:
- **Site URL:** the dashboard URL
- **Redirect URLs:** add `https://<dashboard-domain>/auth/callback`

## 5. Keep-alive
Add the repository variable `BACKEND_URL` (the backend URL). The `keep-alive` workflow pings `/health?deep=1` every 6 hours.

## 6. WhatsApp
Follow [whatsapp-setup.md](whatsapp-setup.md) with the callback `https://<backend-domain>/webhooks/whatsapp`. No tunnel is needed.

## Before going live
- Rotate the Supabase **secret key** and update it in Vercel.
- Turn on **leaked password protection** in Supabase Auth if your plan allows it.
