# DueDash MVP Design

## Context

Solo build, submitted to two hackathons from one codebase:

1. **OpenAI Build Week** (Devpost) — deadline **Jul 21, 5:00 PM PT / Jul 22, 5:30 AM IST**. ~36h from spec time. Must be built with **Codex CLI + GPT-5.6** (need a `/feedback` Codex session ID from the session where most core functionality was built). Prava is not required or judged here. Track: submit under **Work & Productivity** or **Apps for Your Life** (pick one at submission time — product covers both).
2. **Agentic Commerce Hackathon** (Prava, Devfolio) — runs **Jul 31–Aug 2**. Rule: existing work can be the starting point, but a **clearly new workflow** must ship *during* that event. This is why live Prava execution is not required for the OpenAI deadline — it's the natural "new workflow" to build live during the Aug event. If time allows before the OpenAI deadline, a working (even sandbox) Prava call is a bonus, not a blocker.

Product name: **DueDash**. One agent, one dashboard, two modes (Personal / Team) that share a single pipeline and differ only in data source + spend rules.

## Problem it solves

People and small dev teams lose money to recurring costs they stop paying attention to: subscriptions that auto-renew unused, API credits that run out mid-task, domains that expire and get squatted. DueDash watches these signals, decides what state each one is in, and acts on the positive-commerce cases (renew, top up) automatically within a user-set limit, while surfacing cancellation as a one-tap decision instead of guessing.

## Architecture

```
[Collectors] -> [Item Store (SQLite)] -> [GPT-5.6 Decision Engine] -> [Executor] -> [Prava API]
   Gmail                                                                    |
   OpenAI usage                                                    [Dashboard (React)]
   Namecheap                                                    stats, feed, approvals, txn log
```

- Backend: **FastAPI** (Python), SQLite via SQLAlchemy.
- Frontend: **React** (Vite).
- Scheduler: APScheduler inside FastAPI, polls collectors on an interval (default 2 min for demo, configurable). Manual "Run Now" button on the dashboard as an override — safety net if a scheduled tick doesn't land during a live demo.
- Built via **Codex CLI**, using GPT-5.6 for both the coding session and the runtime decision engine calls.

## Components

1. **Collectors** (`collectors/gmail.py`, `collectors/openai_usage.py`, `collectors/namecheap.py`)
   Each returns a list of normalized `Item`s. Independent — if one fails or isn't configured, the others still run.
   - **Gmail** (personal mode): OAuth against a throwaway Gmail account (not the user's main account — safety decision made explicitly). Searches invoice/receipt threads, extracts vendor/amount/renewal date. Ambiguous extractions do not get guessed.
   - **OpenAI usage** (team mode): calls OpenAI's usage/billing endpoint, computes burn rate, compares to a user-set low-balance threshold.
   - **Namecheap** (team mode, stretch): lists domains via API, returns expiry dates. Requires a real Namecheap account + API key — not yet set up, build the collector interface now, wire real credentials when/if available. If unavailable at demo time, this collector is skipped, not faked.

2. **Item store** — SQLite, three tables: `items`, `decisions`, `transactions`.

3. **Decision engine** (`decide.py`) — one GPT-5.6 call per polling cycle over all active items. Structured JSON output per item:
   ```json
   {"item_id": ..., "verdict": "renew_now|topup_now|watch|cancel_candidate", "reasoning": "...", "amount": ...}
   ```

4. **Executor** (`executor.py`)
   - `renew_now` / `topup_now`: check against the Prava spend limit, call Prava SDK, log the transaction (txn id, amount, item, timestamp), update item status.
   - **Prava integration is stubbed by default**: a real SDK call path exists and is exercised end-to-end against Prava's sandbox/test mode if credentials are obtained in time; otherwise it runs against a local mock that returns a synthetic txn id and is clearly labeled "SIMULATED" in the dashboard and README. Never silently fabricate a real-looking transaction id.
   - `cancel_candidate`: never auto-executed. Creates a pending approval card. User one-taps approve → status `approved_cancel`. Actual cancellation stays a human action outside the app; DueDash tracks the decision and the resulting savings.
   - `watch`: no action, re-checked next relevant cycle.
   - Prava failure or limit exceeded → item status `needs_attention`, surfaced in dashboard, no silent retry (avoids double-charge risk).

5. **Dashboard** (React)
   - Mode toggle: Personal / Team.
   - Item list — status, next due date, amount, source badge.
   - Decision feed — verdict + GPT-5.6 reasoning, chronological.
   - Pending approvals — cancel_candidate cards, approve/dismiss.
   - Transaction log — Prava txn id (or SIMULATED marker), amount, item, timestamp.
   - **Stats/graphs**: spend under management (personal vs team split), savings (running total from `approved_cancel` items), spend by category (streaming/SaaS/API/domains), spend trend over time (monthly line), top vendors by spend (bar), upcoming renewals (next-30-days list).

## Data model (SQLite)

- `items`: id, vendor, amount, type, mode(personal|team), source, due_date/threshold, status, dedupe_key(vendor+billing_cycle), created_at, updated_at.
- `decisions`: id, item_id (fk), verdict, reasoning, amount, created_at.
- `transactions`: id, item_id (fk), prava_txn_id, amount, status(real|simulated), created_at.

## Workflow

**Onboarding (once):** connect throwaway Gmail (OAuth) for personal mode; optionally add OpenAI API key (+ Namecheap key if available) for team mode; set Prava spend limit(s) outside the app in Prava's own dashboard once an account exists.

**Poll cycle:** collectors run on schedule → normalize into `Item` → upsert by `(vendor, billing_cycle)` dedupe key (update existing row, never duplicate) → items with ambiguous extraction get status `needs_review` and are held out of the decision engine until the user confirms manually in the dashboard.

**Decision pass:** one GPT-5.6 call per cycle over all active items (new items + items nearing due_date/threshold + stale watch items past re-check window) → verdict + reasoning stored per item.

**Execution:** as described in Executor above.

**Review:** user opens dashboard, sees stats + pending approvals, approves/dismisses cancel_candidates.

## Error handling

- Ambiguous Gmail parse → `needs_review`, never silently guessed.
- Prava failure/limit hit → `needs_attention`, no auto-retry.
- Dedup by `(vendor, billing_cycle)` prevents duplicate items across poll cycles.
- OpenAI usage with no threshold set → `no_threshold_set`, watch-only, no blind topup.
- Namecheap unavailable → collector skipped, rest of pipeline unaffected.

## Submission requirements checklist (OpenAI Build Week)

- [ ] Built primarily via Codex CLI session(s); capture `/feedback` session ID from the session with the bulk of core functionality.
- [ ] Public repo, or private + shared with `testing@devpost.com` and `build-week-event@openai.com`.
- [ ] README: setup instructions, sample/demo data (throwaway Gmail fixtures), how to run.
- [ ] <3 min public YouTube demo video, narrated, explicitly covering how Codex and GPT-5.6 were used.
- [ ] Pick one track at submission (Work & Productivity fits best — team spend management; Apps for Your Life is the secondary framing via personal subs).
- [ ] Clearly label any simulated Prava transactions as simulated, both in UI and README — do not overstate what's live.

## Out of scope for this pass

- Bank/UPI statement parsing (no clean API without an aggregator, cut).
- AWS Cost Explorer (heavier IAM setup, cut).
- Autonomous cancellation execution (Prava isn't built for severing external contracts; stays human-approved).
- Live Namecheap/Prava wiring is best-effort, not a hard requirement — the pipeline must degrade gracefully if either isn't available by submission time.
