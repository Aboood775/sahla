# Claude Code prompts — Sahla (WhatsApp AI support SaaS)

Put CLAUDE.md in the repo root. Run in order. Use plan mode (Shift+Tab) for each phase, approve the plan, then let it build.
After every phase: run tests, try it, commit.

---

## Phase 0 — Monorepo setup
```
Read CLAUDE.md. Scaffold the monorepo exactly as described: backend (FastAPI with uv, config via pydantic-settings, health route, ruff + mypy + pytest configured, Dockerfile), dashboard (Next.js App Router + TS + Tailwind + shadcn/ui, Arabic RTL default + English i18n, Supabase auth login/signup pages), and docker-compose with Postgres+pgvector and Redis for local dev. Add .env.example files. Make sure both apps run and tests pass.
```

## Phase 1 — Database & tenancy
```
Read CLAUDE.md. Create SQLAlchemy models and Alembic migrations for the full data model (pgvector + tsvector with indexes). Implement Supabase JWT verification in FastAPI and a tenancy dependency that loads the current user's business and enforces business_id on every query. Add CRUD routes for businesses (onboarding), catalog_items and slot_rules with tests.
```

## Phase 2 — Knowledge base (RAG)
```
Read CLAUDE.md. Implement document upload (PDF, DOCX, TXT, pasted text) to Supabase Storage, an arq worker that extracts text, chunks it (Arabic-aware), embeds it, and stores chunks. Implement hybrid retrieval (pgvector + Postgres full-text, merged with reciprocal rank fusion). Add routes for listing/deleting documents and a /knowledge/search debug route. Tests with Arabic sample docs.
```

## Phase 3 — Agent + Playground
```
Read CLAUDE.md. Implement the LLM provider abstraction and the agent loop with all tools and guardrails from CLAUDE.md, conversation memory (last N messages + rolling summary), and usage logging. Expose POST /playground/chat that runs the agent for the current business without WhatsApp. Build the Playground page in the dashboard (chat UI, RTL, shows tool calls in a collapsible debug panel). Add seed data for a demo restaurant and a demo clinic.
```

## Phase 4 — Evaluation
```
Read CLAUDE.md. Build the eval harness in backend/tests/eval: YAML conversations for the demo restaurant and clinic (at least 20 each, Egyptian and Saudi dialect, including out-of-scope questions, missing info, order flow, booking flow, handoff requests). Check expected tool calls and must-include facts, print a pass-rate report. Run it and fix the prompt/agent until pass rate is above 90%.
```

## Phase 5 — WhatsApp integration
```
Read CLAUDE.md. Implement the WhatsApp Cloud API client and webhook exactly per the rules in CLAUDE.md (verification, signature check, fast 200, dedup, routing by phone_number_id, human-mode bypass, 24h window, mark as read, interactive buttons for order/booking confirmation). Add the WhatsApp connection settings page in the dashboard (store encrypted token). Write a step-by-step docs/whatsapp-setup.md for connecting a Meta test number and exposing the local webhook with a tunnel.
```

## Phase 6 — Dashboard: Inbox, Orders, Bookings
```
Read CLAUDE.md. Build the dashboard pages: Inbox (conversation list + thread view, live via Supabase Realtime, Take over / Return to bot, agent can reply manually and it sends on WhatsApp), Orders (table, status changes notify the customer on WhatsApp), Bookings (calendar/list view, confirm/cancel with customer notification). Handoff events show a toast + badge.
```

## Phase 7 — Analytics & settings
```
Read CLAUDE.md. Build the Analytics page (messages per day, resolution rate, handoff rate, top questions clustered from customer messages, orders and bookings counts, token cost estimate) and the Settings page (persona, dialect, tone, business hours, handoff keywords). Out-of-hours behavior: bot tells customers the hours and still takes orders/bookings for later.
```

## Phase 8 — Deploy & portfolio
```
Read CLAUDE.md. Prepare production deploy: backend Docker image for Railway/Render with env docs, Upstash Redis, Supabase production project, dashboard on Vercel. Add a landing page (Arabic first) explaining the product with pricing placeholders. Write README.md: problem, solution, demo GIF placeholders, architecture diagram (mermaid), agent design, RAG design, eval results table, setup steps, roadmap.
```

---

### Tips
- Test everything in the Playground first. Only connect WhatsApp in phase 5.
- After any change to the prompt or tools, run the eval (phase 4) again.
- Before you show it to a real shop: run it on their real menu or FAQs in the Playground, and let them try it on their own phone.
