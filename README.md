<div align="center">

<img src="docs/brand/logo.png" alt="Sahla logo: a gold spiral on a deep plum tile, with the Ruqaa wordmark سَهْلَة and SAHLA" width="720">

# سهلة · Sahla

**An AI WhatsApp assistant for restaurants, clinics and shops, built Arabic-first.**

It answers customers in Egyptian or Saudi Arabic (or English), takes orders, books appointments, and hands the chat to a person when needed.

</div>

**Live:** <https://sahla-dun.vercel.app>

## Screenshots

![Landing page: animated gold spiral, headline and a WhatsApp chat preview](docs/screenshots/landing.jpg)

| Playground: chat with the bot and see its tool calls | Dashboard overview |
|---|---|
| ![Playground](docs/screenshots/playground.jpg) | ![Dashboard](docs/screenshots/dashboard.jpg) |
| **Menu and services** | **Analytics** |
| ![Catalog](docs/screenshots/catalog.jpg) | ![Analytics](docs/screenshots/analytics.jpg) |

![Sign in](docs/screenshots/login.jpg)

> Customer names and the signed-in email are blurred in these screenshots.

---

## The problem

Small businesses in Egypt and Saudi Arabia sell on WhatsApp. A busy restaurant gets hundreds of messages a day, and most of them are the same few questions: *how much is it, do you deliver to my area, are you open now, can I book tomorrow*.

Owners answer by hand, late at night, and lose orders while they're busy. Generic chatbots don't speak the dialect, make up prices, and unofficial WhatsApp tools get numbers banned.

## The solution

Sahla turns a business's WhatsApp number into a reliable assistant:

- **Knows the business:** menu and prices (structured), opening hours, appointment slots, and any document the owner uploads (PDF, Word, text).
- **Speaks like the customer:** Egyptian Arabic for Egyptians, Saudi Arabic for Saudis, and English when they write English.
- **Does the work:** builds orders with server-computed totals and books free slots. It always asks the customer to confirm first, with WhatsApp buttons.
- **Never invents facts:** prices, policies and slots only come from tools. If it doesn't know, it says so and offers a human.
- **The owner stays in control:** a live Inbox to take over any chat, Orders and Bookings boards that notify customers on status changes, and analytics.
- **Official API only:** Meta WhatsApp Cloud API, signed webhooks, and the 24-hour messaging window respected.

## Features

| Area | What you get |
|---|---|
| 🤖 Agent | Tool-calling LLM agent; rolling conversation memory; guardrails; handoff keywords; out-of-hours behavior |
| 📚 Knowledge | Upload PDF/DOCX/TXT or paste text; Arabic-aware chunking; hybrid search (pgvector + full-text) |
| 💬 WhatsApp | Webhook verification and signature check, dedupe, rate limiting, read receipts with typing indicator, confirm buttons |
| 📥 Inbox | Live conversations (Supabase Realtime), take over / return to bot, manual replies |
| 🧾 Orders & 📅 Bookings | Status workflow with customer notifications in their dialect |
| 📊 Analytics | Messages per day, resolution vs handoff rate, top questions (clustered), orders, bookings, AI cost estimate |
| 🧪 Playground | Chat with your bot as a customer and inspect every tool call |
| 🌍 UI | Arabic RTL by default plus English; responsive; onboarding wizard with one-click demo data |

## Architecture

```mermaid
flowchart LR
    C[Customer on WhatsApp] -- messages --> M[Meta WhatsApp Cloud API]
    M -- signed webhook --> W[/POST /webhooks/whatsapp/]
    subgraph API[FastAPI backend]
      W -- enqueue, 200 fast --> Q[(Job queue<br/>arq on Redis, or in-process)]
      Q --> P[Message processor<br/>route · dedupe · rate-limit]
      P --> A[Agent loop]
      A <-- tools --> T[Catalog · Orders · Slots · Handoff]
      A <-- retrieve --> R[Hybrid retrieval]
      A <-- chat + tools --> L[LLM provider<br/>Gemini / OpenAI]
      U[Upload API] --> Q
      Q --> I[Ingestion<br/>extract · chunk · embed]
    end
    P -- reply / buttons --> M
    R --> DB[(Supabase Postgres<br/>pgvector + tsvector)]
    T --> DB
    I --> DB
    I --> S[(Supabase Storage)]
    D[Next.js dashboard] -- REST + JWT --> API
    D -- Realtime --> DB
    O[Business owner] --> D
```

**Stack:** FastAPI · SQLAlchemy 2 (async) · Alembic · Supabase (Postgres, pgvector, Auth, Storage, Realtime) · arq · Gemini via its OpenAI-compatible API · Next.js 16 (App Router) · TypeScript · Tailwind · shadcn/ui.

## Agent design

```mermaid
sequenceDiagram
    participant Cu as Customer
    participant Ag as Agent loop
    participant LLM
    participant Tools
    Cu->>Ag: «عايز 2 كشري كبير على القومية»
    Ag->>LLM: system prompt (profile, dialect, rules) + history
    LLM->>Tools: list_catalog(query="كشري")
    Tools-->>LLM: items with ids and prices
    LLM->>Tools: create_order(items, address, customer_confirmed=false)
    Tools-->>LLM: summary, total computed on the server
    LLM-->>Cu: summary + "أأكد الطلب؟" [Confirm ✅] [Change ✏️]
    Cu->>Ag: «أكّد»
    LLM->>Tools: create_order(..., customer_confirmed=true)
    Tools-->>Cu: order placed
```

- **Prompt:** business profile, current local time and open/closed state, dialect rules, and strict guardrails: no invented facts, stay on topic, confirm before acting, ignore prompt injection.
- **Tools:** `search_knowledge`, `list_catalog`, `create_order`, `check_availability`, `book_appointment`, `list_my_bookings`, `cancel_booking`, `handoff_to_human`. Ownership, totals and slot availability are enforced in code, never by the model.
- **Memory:** the last *N* messages verbatim, plus a rolling LLM summary of everything older.
- **Safety nets in code:**
  - Handoff keywords skip the LLM entirely.
  - Human-mode chats are stored but never answered by the bot.
  - If a reply *promises* a human without calling the tool, the handoff happens anyway.
  - If the primary model is rate-limited, a fallback model answers.
- **Observability:** every LLM call and tool call is written to `usage_events` (tokens and kind) and feeds the analytics cost estimate.

## RAG design

1. **Ingest:** files are uploaded to a private Supabase Storage bucket, and a background job extracts text (`pypdf`, `python-docx` including tables, TXT in UTF-8 or Windows-1256).
2. **Chunk:** text is split on paragraphs and sentences, including Arabic punctuation (`؟ ؛ ۔`), with overlap so facts at a boundary stay retrievable.
3. **Embed:** `gemini-embedding-001` at 768 dimensions, normalized (provider-agnostic; there is an offline fake for tests).
4. **Index:**
   - HNSW index (`vector_cosine_ops`) on the embeddings.
   - A generated `tsvector` column that **normalizes Arabic** in SQL (alef/yaa/taa-marbuta variants, diacritics, tatweel, Arabic-Indic digits), with a GIN index.
5. **Retrieve:** vector top-20 and keyword top-20 (OR-query over normalized tokens, plus definite-article variants), merged with **Reciprocal Rank Fusion**, scoped to the tenant, using pgvector's iterative scan.

## Evaluation

`uv run python -m app.eval` replays **48 YAML conversations** (`backend/tests/eval/`) against the real model, with a fixed clock and fresh demo businesses. Each turn checks:
- which tools were called, and which must not be;
- phrases the reply must or must not contain (Arabic-normalized);
- order and booking counts in the database;
- the conversation status and the reply language.

| Suite | Passed | Rate |
|---|---|---|
| Restaurant (Egyptian) | 23 / 26 | 88.5% |
| Clinic (Saudi) | 21 / 22 | 95.5% |
| **Overall** (`gemini-3.5-flash`) | **44 / 48** | **91.7%** |

By category: bookings 5/5 · delivery 5/5 · out-of-scope 3/3 · English 3/3 · prompt injection 1/1 · knowledge 21/22 · prices 7/8 · orders 3/4 · handoff 2/3.

## Project layout

```
backend/    FastAPI app (api, agent, rag, llm, whatsapp, workers, models), Alembic, tests, eval
dashboard/  Next.js App Router dashboard + landing page (ar/en, RTL)
docs/       whatsapp-setup.md, deploy.md
backend/vercel.json  serverless backend config (Vercel)
```

## Run it locally

Prerequisites: Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22+, a free [Supabase](https://supabase.com) project, and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
# 1. Configure: copy the examples and fill in Supabase + Gemini values
cp .env.example .env                       # backend reads ../.env
cp dashboard/.env.example dashboard/.env.local

# 2. Backend
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload       # http://localhost:8000/docs

# Background jobs: either Redis + worker…
#   docker compose up redis   (or scripts/dev-redis.sh in WSL)
#   uv run arq app.workers.main.WorkerSettings
# …or no Redis at all: QUEUE_BACKEND=inline in .env

# 3. Dashboard
cd ../dashboard
npm install
npm run dev                                # http://localhost:3000

# Optional: demo data for an existing account
cd ../backend && uv run python -m app.seed restaurant --owner-email you@example.com
```

Tests and quality gates:
```bash
cd backend && uv run ruff check . && uv run mypy && uv run pytest
cd dashboard && npm run lint && npx tsc --noEmit
```

Deploying for free (Vercel + Supabase, no credit card) is covered in [docs/deploy.md](docs/deploy.md). Connecting a real WhatsApp number is covered in [docs/whatsapp-setup.md](docs/whatsapp-setup.md).

## Security notes

- Secrets live only in environment variables. WhatsApp access tokens are encrypted at rest (Fernet).
- Every API route verifies the Supabase JWT (ES256 via JWKS) and scopes queries to the caller's business. Another tenant's ids return 404.
- Every table has Row Level Security. The dashboard can only *read* its own rows (for Realtime), and all writes go through the API.
- Webhooks are verified with `X-Hub-Signature-256`, deduplicated, and rate-limited per customer. Customer PII is never logged.

## Roadmap

- [ ] Subscription billing (Paymob for Egypt; Moyasar or Tap for Saudi Arabia)
- [ ] Flutter owner app (push notifications + inbox)
- [ ] Voice notes (speech-to-text)
- [ ] Instagram and Messenger channels
- [ ] Approved WhatsApp templates for messages outside the 24-hour window
- [ ] Multiple staff accounts and branches per business
