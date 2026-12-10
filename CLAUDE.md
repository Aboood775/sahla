# Sahla (سهلة) — WhatsApp AI Customer-Support SaaS — CLAUDE.md

> Product name: **Sahla** (سهلة).

## Product
Multi-tenant SaaS: a business (restaurant, clinic, shop) signs up, uploads its menu / services / FAQs,
connects its WhatsApp number, and gets an AI agent that answers customers in Arabic (Egyptian / Saudi dialect)
and English, takes orders, books appointments, and hands off to a human when needed.
Target markets: Egypt (Zagazig first) and Saudi Arabia.

### Core features (MVP)
- Business signup / login, onboarding wizard (business type, name, hours, dialect, tone).
- Knowledge base: upload PDF / DOCX / TXT / pasted text / menu items → chunked + embedded (RAG).
- Catalog: products or services with prices (structured, editable table).
- Appointment slots (for clinics/salons): working hours, slot length, capacity.
- AI agent on WhatsApp: answers from knowledge, takes orders, books appointments, hands off to a human.
- Dashboard:
  - **Inbox**: all conversations, live, with "Take over" (pause bot) / "Return to bot".
  - **Orders** and **Bookings** lists with status updates (notifies the customer on WhatsApp).
  - **Playground**: web chat simulator that talks to the same agent (test without WhatsApp).
  - **Analytics**: messages/day, resolution rate (no handoff), top questions, orders, bookings.
  - **Settings**: bot persona, dialect, business hours, handoff keywords, WhatsApp connection.
- Arabic (RTL) + English UI.

### Later (not MVP)
- Subscription billing (Paymob for Egypt, Moyasar or Tap for Saudi Arabia).
- Flutter owner app (notifications + inbox on mobile).
- Voice-note support (speech-to-text on incoming audio).
- Instagram / Messenger channels.

## Tech stack
- **Backend**: Python 3.12, **FastAPI**, Pydantic v2, SQLAlchemy 2 (async) + Alembic, `uv` for deps.
- **DB**: **Supabase Postgres + pgvector** (embeddings), Supabase Auth (JWT verified in FastAPI), Supabase Storage (uploaded files).
- **Queue**: background tasks via **arq** (Redis) for ingestion and outgoing messages. (Upstash Redis in prod.)
- **LLM**: provider-agnostic layer `app/llm/` (OpenAI-compatible client; Gemini/OpenAI selectable via env). Tool/function calling required.
- **Embeddings**: provider-agnostic, dimension in config; multilingual model (Arabic quality matters).
- **WhatsApp**: **Official Meta WhatsApp Cloud API only** (no unofficial libraries — they get numbers banned).
- **Dashboard**: **Next.js (App Router) + TypeScript + Tailwind + shadcn/ui**, Supabase JS for auth + Realtime, deployed on **Vercel**.
- **Backend deploy**: Docker → Railway / Render / Fly.io.
- **Tests**: pytest (+ pytest-asyncio), httpx test client. Playwright optional for dashboard.

## Repo layout (monorepo)
```
backend/
  app/
    main.py
    config.py
    api/            # routers: auth, businesses, knowledge, catalog, slots, conversations, orders, bookings, analytics, playground
    webhooks/       # whatsapp.py (verify + receive)
    agent/          # agent loop, tools, prompts, guardrails
    rag/            # loaders, chunking, embedding, retrieval (hybrid: pgvector + Postgres full-text)
    llm/            # provider abstraction
    whatsapp/       # Cloud API client (send text, templates, interactive buttons/lists, mark read)
    models/         # SQLAlchemy models
    schemas/        # Pydantic
    workers/        # arq tasks
    core/           # security, tenancy, logging, errors
  alembic/
  tests/
  Dockerfile
dashboard/          # Next.js app
docs/               # architecture.md, demo script, screenshots
docker-compose.yml  # postgres+pgvector, redis for local dev
```

## Data model (all tenant tables have `business_id`; enforce tenancy in every query)
- `businesses(id, owner_user_id, name, type['restaurant','clinic','shop','other'], dialect['eg','sa','en'], tone, timezone, hours jsonb, handoff_keywords text[], created_at)`
- `whatsapp_accounts(id, business_id, phone_number_id, waba_id, display_phone, access_token_encrypted, verified)`
- `documents(id, business_id, filename, storage_path, status['pending','processing','ready','failed'], error)`
- `chunks(id, business_id, document_id, content, embedding vector, tsv tsvector, metadata jsonb)`
- `catalog_items(id, business_id, name_ar, name_en, description, price, currency, category, is_available)`
- `slot_rules(id, business_id, weekday, start_time, end_time, slot_minutes, capacity)`
- `customers(id, business_id, wa_id, name, phone, created_at)`
- `conversations(id, business_id, customer_id, status['bot','human','closed'], last_message_at)`
- `messages(id, business_id, conversation_id, direction['in','out'], sender['customer','bot','agent'], type, content, wa_message_id unique, created_at)`
- `orders(id, business_id, customer_id, items jsonb, total, status['new','confirmed','preparing','delivered','cancelled'], address, notes, created_at)`
- `bookings(id, business_id, customer_id, service, starts_at, status['booked','confirmed','cancelled','done'], notes)`
- `usage_events(id, business_id, kind, tokens_in, tokens_out, created_at)`

## WhatsApp webhook rules
- `GET /webhooks/whatsapp` → verify token handshake.
- `POST /webhooks/whatsapp` → verify `X-Hub-Signature-256` with app secret, **return 200 fast**, enqueue processing.
- Deduplicate by `wa_message_id` (Meta retries).
- Route to business by `phone_number_id`.
- If conversation status = `human`, store message and do NOT call the agent.
- Respect the 24-hour customer-service window: outside it, only approved templates may be sent.
- Mark messages as read; send typing-like UX via quick replies where useful.

## Agent design
- Loop: system prompt (business profile + dialect + rules) → conversation history (last N msgs + rolling summary) → LLM with tools → execute tools → reply.
- Tools:
  - `search_knowledge(query)` → hybrid retrieval, top-k with sources.
  - `list_catalog(category?, query?, max_price?)`
  - `create_order(items[{item_id, qty}], address?, notes?)` → returns summary; ask customer to confirm before finalizing.
  - `check_availability(date, service?)` / `book_appointment(starts_at, service, name)`
  - `cancel_booking(booking_id)`
  - `handoff_to_human(reason)` → sets conversation to `human`, notifies dashboard in realtime.
- Guardrails:
  - Never invent prices, items, policies, or slots: must come from tools.
  - If knowledge does not contain the answer → say so politely and offer handoff.
  - Stay on business topics; refuse unrelated requests briefly.
  - Replies short (WhatsApp style), match customer's language/dialect.
  - Confirm orders and bookings explicitly before creating them.
- Log every tool call and token usage to `usage_events`.

## Evaluation
- `backend/tests/eval/` : YAML test conversations per business type (restaurant, clinic) with expected tool calls / must-include facts.
- Script `uv run python -m app.eval` prints pass rate. Run it after any prompt/agent change.

## Security
- Secrets only in env (`.env` local, platform secrets in prod). Commit `.env.example` only.
- Encrypt WhatsApp access tokens at rest (Fernet key from env).
- Every API route checks the JWT and that the business belongs to the user.
- Rate-limit webhook processing per customer to avoid abuse / LLM cost spikes.
- No customer PII in logs.

## Conventions
- Type hints everywhere; `ruff` + `mypy` clean; pytest green before finishing any task.
- Async all the way in the backend.
- Small commits, one feature per commit, conventional commit messages.
- Dashboard: server components by default, all strings in i18n files (ar default, RTL), loading/error/empty states on every page.
- Don't add libraries not listed here without asking.
