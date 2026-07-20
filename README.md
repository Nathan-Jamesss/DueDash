# DueDash

An autonomous recurring-cost agent: perceive → recall → decide → act → learn.

DueDash watches personal subscriptions and team SaaS/API spend (via Gmail receipts and
its own Gemini usage meter), decides what to do about each one using Gemini informed by
a persistent memory of your past decisions, and executes renewals/top-ups through Prava's
sandbox — gated by a mandatory passkey approval on every payment. Cancellation is always
a human-approved suggestion, never silent.

## Prerequisites

1. A free Gemini API key from https://aistudio.google.com
2. A Prava sandbox account at https://dashboard.prava.space — create `sk_test_*`/`pk_test_*` keys
3. (Optional, for live Gmail detection) A throwaway Gmail account + Google Cloud OAuth
   client (Desktop app) with the Gmail API enabled

## Setup

```bash
# Backend
cd backend
pip install -e ".[dev]"
cp .env.example .env   # fill in GEMINI_API_KEY, PRAVA_SECRET_KEY, PRAVA_PUBLISHABLE_KEY
python -m scripts.seed_demo_data   # seeds sample data so the dashboard isn't empty
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Backend runs at http://localhost:8000, frontend at http://localhost:5173.

## Sample data

`python -m scripts.seed_demo_data` seeds four representative items (Netflix, Spotify,
Notion — personal; Vercel — team) plus a baseline usage-history row, so stats and charts
are populated on first run without needing a live Gmail connection. The domain-renewal
item and ongoing Gemini usage tracking are live from the app itself (see below).

## What's real vs. seeded

- **Gmail receipt detection**: the parsing logic (`app/collectors/gmail.py`) is real and
  was verified end-to-end against a real Gmail inbox via OAuth during development —
  correct vendor, amount, and due-date extraction confirmed against live API responses.
  The throwaway account used for that verification was subsequently disabled by Google's
  own abuse detection (a brand-new account doing OAuth + API-driven email activity reads
  as bot behavior) — an account-level risk, not a defect in the collector. The shipped
  demo therefore runs on `scripts/seed_demo_data.py` with the same representative values
  that were confirmed live. To re-verify against real Gmail: connect a throwaway account
  that has been used normally for a while first (see the caution note in
  `scripts/seed_gmail_inbox.py`), or point it at a real personal inbox with
  `gmail.readonly` only.
- **Gemini API usage tracking**: fully real — DueDash meters its own token usage per
  decision cycle and shows real burn rate against your configured monthly budget.
- **Domain-renewal item**: seeded (`source: "fixture"`), clearly labeled `SEEDED DEMO` in
  the UI — no registrar account is wired up.
- **Prava payments**: real sandbox transactions (`https://sandbox.api.prava.space`, test
  cards, real WebAuthn passkey prompts, no real money moved) — verified live: a real
  session was created against the sandbox with a real `session_id`/`iframe_url` returned.
  Any transaction not backed by a real sandbox response is labeled `SIMULATED`, never
  presented as real.

## Testing

```bash
cd backend && pytest -v
cd frontend && npm test
```
