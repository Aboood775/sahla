# Free deployment (no credit card)

Everything below uses free plans. If any service asks for a credit card, **stop**: that service isn't free for this setup.

| Part | Where | Free plan notes |
|---|---|---|
| Dashboard + landing (Next.js) | **Vercel** Hobby | Free for personal/non-commercial projects |
| Backend API + background jobs | **Render** free web service | 750 h/month; sleeps after ~15 min idle (see keep-alive below) |
| Database, Auth, Storage, Realtime | **Supabase** free | Already set up; pauses after a week with no activity (the keep-alive ping counts as activity) |
| LLM + embeddings | **Gemini API** free tier | Rate-limited; Sahla falls back to a lighter model automatically |
| Uptime | **GitHub Actions** | Free for public repos; pings `/health` every 10 minutes |

No Redis is needed in production: `QUEUE_BACKEND=inline` runs the background jobs inside the single API process.

## 1. Backend on Render
1. Sign in at <https://render.com> with GitHub.
2. **New → Blueprint**, pick this repository. Render reads [`render.yaml`](../render.yaml).
3. Fill in the secret values it asks for (same as your local `.env`):
   `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`, `GEMINI_API_KEY`, `FERNET_KEY`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET` (leave empty until you connect Meta), and `CORS_ORIGINS` (set it after step 2, e.g. `["https://sahla.vercel.app"]`).
4. Deploy. When it's live, open `https://<your-service>.onrender.com/health`. It should return `{"status":"ok"}`.

Migrations run automatically on every start (`alembic upgrade head`).

## 2. Dashboard on Vercel
1. Sign in at <https://vercel.com> with GitHub, then **Add New → Project** and import this repository.
2. **Root Directory:** `dashboard`. The framework preset is detected automatically.
3. Environment variables:
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`
   - `NEXT_PUBLIC_API_URL`: your Render URL
4. Deploy, then copy the URL (for example `https://sahla.vercel.app`) into Render's `CORS_ORIGINS`.

## 3. Supabase Auth URLs
In Supabase, go to **Authentication → URL Configuration**:
- **Site URL:** your Vercel URL
- **Redirect URLs:** add `https://<your-vercel-domain>/auth/callback`

Without this, confirmation emails link to `localhost`.

## 4. Keep the backend awake
In GitHub, go to **Settings → Secrets and variables → Actions → Variables** and add `BACKEND_URL` = your Render URL. The `keep-alive` workflow pings it every 10 minutes.

Even if it sleeps, Meta retries webhook deliveries, so messages are delayed, not lost.

## 5. WhatsApp
Follow [whatsapp-setup.md](whatsapp-setup.md), using the Render URL as the callback (`https://<render-url>/webhooks/whatsapp`). No tunnel is needed.

## Before going live
- Rotate the Supabase **secret key** (Settings → API Keys → New secret key; delete the old one) and update it on Render.
- Turn on **leaked password protection** in Supabase Auth if your plan allows it.
