# DueDash MVP Design

## Context

Solo build, single target: **Agentic Commerce Hackathon** (Prava, Devfolio) — runs **Jul 31–Aug 2, 2026** (48h event), ~11 days out from spec time.

Hackathon rules that shape this build:
- Must build a working product where an **AI agent discovers, decides, and completes a transaction using Prava**. Prava is central and must be real (sandbox/test mode at minimum), not stubbed.
- Judges score: does it work, solves a clear problem, agent takes meaningful action, **handles payments clearly**, could become a real product. (Visa is the $40k sponsor here — payment clarity carries weight.)
- Existing work can be the **starting point** but a **clearly new workflow** must ship *during* the event. Disclose anything built before.
- Every approved participant gets **$100 OpenAI credits** — this funds the decision engine's LLM calls (user has no paid OpenAI/Codex key; free-tier Codex was the earlier constraint). Using OpenAI also makes the project eligible for the OpenAI $10k award.

**Build split for compliance:**
- **Built before the event (disclosed starting point):** collectors (Gmail, OpenAI usage, Namecheap), item store, decision engine, dashboard + stats. This is the "detection and insight" half.
- **Built live during the event (the new workflow):** the full **Prava execution layer** — the agent actually completing transactions (renew subscription, top up API credits, renew domain) through Prava within a user-set spend limit, with the transaction proof surfaced in the UI. This is the "agent finishes the job" half and is the genuinely new capability shipped during Jul 31–Aug 2.

Product name: **DueDash**. One agent, one dashboard, two modes (Personal / Team) that share a single pipeline and differ only in data source + spend rules.

## Problem it solves

People and small dev teams lose money to recurring costs they stop paying attention to: subscriptions that auto-renew unused, API credits that run out mid-task, domains that expire and get squatted. DueDash watches these signals, decides what state each one is in, and acts on the positive-commerce cases (renew, top up, renew domain) automatically within a user-set limit via Prava, while surfacing cancellation as a one-tap decision instead of guessing.

## Architecture

```
[Collectors] -> [Item Store (SQLite)] -> [OpenAI Decision Engine] -> [Executor] -> [Prava API]
   Gmail                                                                    |
   OpenAI usage                                                    [Dashboard (React)]
   Namecheap                                                    stats, feed, approvals, txn log
```

- Backend: **FastAPI** (Python), SQLite via SQLAlchemy.
- Frontend: **React** (Vite).
- Scheduler: APScheduler inside FastAPI, polls collectors on an interval (default 2 min for demo, configurable). Manual "Run Now" button on the dashboard as an override — safety net if a scheduled tick doesn't land during a live demo.
- LLM: **OpenAI** (funded by the $100 participant credits), behind a thin interface so the provider can be swapped if needed.

## Components

1. **Collectors** (`collectors/gmail.py`, `collectors/openai_usage.py`, `collectors/namecheap.py`)
   Each returns a list of normalized `Item`s. Independent — if one fails or isn't configured, the others still run.
   - **Gmail** (personal mode): OAuth against a throwaway Gmail account (not the user's main account — safety decision made explicitly). Searches invoice/receipt threads, extracts vendor/amount/renewal date. Ambiguous extractions do not get guessed.
   - **OpenAI usage** (team mode): calls OpenAI's usage/billing endpoint, computes burn rate, compares to a user-set low-balance threshold.
   - **Namecheap** (team mode): lists domains via API, returns expiry dates. Requires a Namecheap account + API key (to be set up before the event). Domain renewal is a real purchase and one of the strongest Prava demos. If unavailable at demo time, this collector is skipped, not faked.

2. **Item store** — SQLite, three tables: `items`, `decisions`, `transactions`.

3. **Decision engine** (`decide.py`) — one OpenAI call per polling cycle over all active items. Structured JSON output per item:
   ```json
   {"item_id": ..., "verdict": "renew_now|topup_now|watch|cancel_candidate", "reasoning": "...", "amount": ...}
   ```

4. **Executor** (`executor.py`) — this is the Prava execution layer, the new workflow built live during the event.
   - `renew_now` / `topup_now` (and domain renewal): check the amount against the user's Prava spend limit, call the Prava SDK/API to complete the transaction using its one-time card/wallet, log the transaction (Prava txn id, amount, item, timestamp), update item status.
   - **Prava runs against its sandbox/test mode** for the demo — no real cards charged live on stage. Real transaction ids from sandbox are shown as proof. A local mock exists only as a dev fallback when the sandbox is unreachable, and any mocked transaction is clearly labeled "SIMULATED" in the dashboard and README. Never present a mock id as a real one.
   - `cancel_candidate`: never auto-executed (Prava is a payments layer, not built to sever external contracts; also safer as a product). Creates a pending approval card. User one-taps approve → status `approved_cancel`. Actual cancellation stays a human action outside the app; DueDash tracks the decision and resulting savings.
   - `watch`: no action, re-checked next relevant cycle.
   - Prava failure or limit exceeded → item status `needs_attention`, surfaced in dashboard, no silent retry (avoids double-charge risk).

5. **Dashboard** (React)
   - Mode toggle: Personal / Team.
   - Item list — status, next due date, amount, source badge.
   - Decision feed — verdict + reasoning, chronological.
   - Pending approvals — cancel_candidate cards, approve/dismiss.
   - Transaction log — Prava txn id, amount, item, timestamp, spend-limit remaining. Payment clarity is a judged criterion, so this view is prominent: every agent-initiated payment shows what was charged, against which limit, and the Prava txn id as proof.
   - **Stats/graphs**: spend under management (personal vs team split), savings (running total from `approved_cancel` items), spend by category (streaming/SaaS/API/domains), spend trend over time (monthly line), top vendors by spend (bar), upcoming renewals (next-30-days list).

## Data model (SQLite)

- `items`: id, vendor, amount, type, mode(personal|team), source, due_date/threshold, status, dedupe_key(vendor+billing_cycle), created_at, updated_at.
- `decisions`: id, item_id (fk), verdict, reasoning, amount, created_at.
- `transactions`: id, item_id (fk), prava_txn_id, amount, status(real|simulated), spend_limit_remaining, created_at.

## Workflow

**Onboarding (once):** connect throwaway Gmail (OAuth) for personal mode; add OpenAI API key (funded by participant credits) and Namecheap key for team mode; set the Prava spend limit in Prava's own dashboard.

**Poll cycle:** collectors run on schedule → normalize into `Item` → upsert by `(vendor, billing_cycle)` dedupe key (update existing row, never duplicate) → items with ambiguous extraction get status `needs_review` and are held out of the decision engine until the user confirms manually.

**Decision pass:** one OpenAI call per cycle over all active items (new items + items nearing due_date/threshold + stale watch items past re-check window) → verdict + reasoning stored per item.

**Execution:** as described in Executor above — the agent completes positive-commerce transactions through Prava within the spend limit; cancellation stays human-approved.

**Review:** user opens dashboard, sees stats + transaction proof + pending approvals, approves/dismisses cancel_candidates.

## Error handling

- Ambiguous Gmail parse → `needs_review`, never silently guessed.
- Prava failure/limit hit → `needs_attention`, no auto-retry.
- Dedup by `(vendor, billing_cycle)` prevents duplicate items across poll cycles.
- OpenAI usage with no threshold set → `no_threshold_set`, watch-only, no blind topup.
- Namecheap unavailable → collector skipped, rest of pipeline unaffected.

## Submission requirements checklist (Agentic Commerce Hackathon)

- [ ] Apply on Devfolio, get accepted, RSVP within 3 days, join Discord (mandatory).
- [ ] Request/confirm $100 OpenAI participant credits for the decision engine.
- [ ] Set up Prava account + sandbox credentials; confirm sandbox/test mode from Prava docs.
- [ ] Set up Namecheap account + API key (for the domain renewal demo).
- [ ] Create throwaway Gmail + seed it with realistic subscription receipts for the demo.
- [ ] During the event: build the Prava execution layer as the new workflow; disclose the pre-event base repo as the starting point.
- [ ] Working demo showing the agent completing a transaction via Prava, with the txn id and spend limit visible.
- [ ] Clearly label any simulated (non-sandbox) transactions as simulated in UI and README.

## Out of scope for this pass

- Bank/UPI statement parsing (no clean API without an aggregator, cut).
- AWS Cost Explorer (heavier IAM setup, cut).
- Autonomous cancellation execution (Prava isn't built for severing external contracts; stays human-approved).
- If Namecheap or Prava sandbox blocks setup, the pipeline degrades gracefully (that collector/executor path skipped or clearly marked simulated) rather than faking a live result.
