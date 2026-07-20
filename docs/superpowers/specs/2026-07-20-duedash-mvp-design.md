# DueDash MVP Design

## Context

Solo build, single target: **Agentic Commerce Hackathon** (Prava, Devfolio) — runs **Jul 31–Aug 2, 2026** (48h event), ~11 days out from spec time.

Hackathon rules that shape this build:
- Must build a working product where an **AI agent discovers, decides, and completes a transaction using Prava**. Prava is central and must be real (sandbox/test mode at minimum), not stubbed.
- Judges score: does it work, solves a clear problem, agent takes meaningful action, **handles payments clearly**, could become a real product. (Visa is the $40k sponsor here — payment clarity carries weight.)
- Existing work can be the **starting point** but a **clearly new workflow** must ship *during* the event. Disclose anything built before.
- LLM for the decision engine is **Gemini** via a free Google AI Studio key (no billing/card). The user has no paid OpenAI/Codex key, and this hackathon mandates no specific LLM. The $100 OpenAI participant credit is not relied upon (and the OpenAI-usage award is forfeited — irrelevant with the OpenAI hackathon dropped).

**Prava model — verified from docs (docs.prava.space), constrains the design:**
- Prava issues one-time, merchant-scoped card credentials. The flow is: agent requests permission (merchant, amount, constraints) → user approves with a **passkey (WebAuthn / Touch ID / Face ID)** → Prava exchanges it for a one-time credential → agent completes checkout at the merchant.
- **A passkey approval is required for every payment intent** (register/update/delete mandate). There is no unattended fallback. Mandate **frequency is `one_time` only** today (recurring is planned, not shipped). So the agent **cannot** silently charge on a schedule.
- Therefore DueDash is **agent-decided, human-approved-by-passkey**, not silently autonomous. The autonomy is in detection + decision + preparation + checkout execution; the user contributes one biometric tap per payment. This is compliant with Prava and stronger for the "handles payments clearly" criterion (a live Touch ID tap is good demo evidence).
- Spend is still bounded: mandate amount threshold (enforced at the card-network level), owner checkout quota, concurrency limit, and optional per-purchase approval — all set in the Prava Pay owner dashboard.
- **Use the REST API / SDK integration path** (has sandbox at `https://sandbox.api.prava.space`, self-serve `sk_test_*`/`pk_test_*` keys, test cards, no real money). The **CLI/MCP path is live-only (real cards, no sandbox)** and is the wrong choice for a demo. Sandbox is available immediately — no hackathon acceptance needed to start Prava integration.

**Build split for compliance:**
- **Built before the event (disclosed starting point):** collectors (Gmail, OpenAI usage, Namecheap), item store, decision engine, dashboard + stats. This is the "detection and insight" half.
- **Built live during the event (the new workflow):** the full **Prava execution layer** — the agent actually completing transactions (renew subscription, top up API credits, renew domain) through Prava within a user-set spend limit, with the transaction proof surfaced in the UI. This is the "agent finishes the job" half and is the genuinely new capability shipped during Jul 31–Aug 2.

Product name: **DueDash**. One autonomous agent, one dashboard, two modes (Personal / Team) that share a single pipeline and differ only in data source + spend rules.

**Agentic framing.** DueDash runs a **perceive → recall → decide → act → learn** loop, not a static cron parser:
- *Perceive*: collectors pull the current state of recurring costs.
- *Recall*: a memory subsystem loads relevant learned preferences, past decisions, and vendor patterns into the decision context.
- *Decide*: Gemini judges each item, informed by memory, and produces a verdict + reasoning.
- *Act*: the executor prepares a Prava payment; a human-in-the-loop checkpoint (passkey approval, or cancel approval) gates every money move.
- *Learn*: the user's approve/dismiss actions and transaction outcomes are written back to memory, so decisions get more accurate across sessions.
This is what makes it an agent: persistent cross-session memory, real tool use (Gmail, Gemini, Prava), handling ambiguous inputs (messy receipts), and human-in-the-loop checkpoints at the critical (payment) steps.

## Problem it solves

People and small dev teams lose money to recurring costs they stop paying attention to: subscriptions that auto-renew unused, API credits that run out mid-task, domains that expire and get squatted. DueDash watches these signals, decides what state each one is in, and for the positive-commerce cases (renew, top up, renew domain) it prepares the payment through Prava and hands the user a one-tap, passkey-approved confirmation — so the money only moves on a deliberate biometric approval, bounded by the user's spend limit. Cancellation is surfaced as a one-tap decision instead of being guessed at or executed silently.

## Architecture

```
[Collectors] -> [Item Store (SQLite)] -> [Gemini Decision Engine] -> [Executor] -> [Prava API]
   Gmail (personal + team)                    ^   ^                            |
   Usage meter (real Gemini tokens) ----------+   |                  [Dashboard (React)]
   Demo fixtures (domain only, seeded)            |                  stats, feed, approvals, txn log
                                          [Memory subsystem] <--- learns from approve/dismiss + outcomes
```

- Backend: **FastAPI** (Python), SQLite via SQLAlchemy.
- Frontend: **React** (Vite).
- Scheduler: APScheduler inside FastAPI, polls collectors on an interval (default 2 min for demo, configurable). Manual "Run Now" button on the dashboard as an override — safety net if a scheduled tick doesn't land during a live demo.
- LLM: **Gemini** (free API key from Google AI Studio — no billing/card needed), behind a thin interface so the provider can be swapped if needed. Chosen because the user has no paid OpenAI/Codex key; the Prava hackathon does not require any specific LLM. Trade-off: forfeits the OpenAI-usage award, which is irrelevant now that the OpenAI hackathon is dropped.

## Components

1. **Collectors** (`collectors/gmail.py`, `collectors/usage_meter.py`, `collectors/fixtures.py`)
   Each returns a list of normalized `Item`s. Independent — if one fails or isn't configured, the others still run. Detection is Gmail + a real self-metered usage source: the user has no paid OpenAI key and no domain-registrar account, so vendor-side OpenAI-usage and Namecheap collectors are out of scope. Gmail captures API-billing and domain-renewal *emails*, and the usage meter provides real API-credit burn from DueDash's own Gemini calls.
   - **Gmail** (both modes): OAuth against a throwaway Gmail account (not the user's main account — safety decision made explicitly). Searches invoice/receipt threads, extracts vendor/amount/renewal date/type. Ambiguous extractions do not get guessed. Mode is a field on the resulting item, driven by inbox/label + rules: **personal mode** = personal subscriptions (streaming, consumer apps); **team mode** = SaaS/dev receipts (GitHub, Vercel, cloud invoices, domain renewals).
   - **Usage meter** (`usage_meter.py`, team mode): wraps the Gemini client and records `usageMetadata` (prompt/candidates/total tokens) per call into a `usage` table. Aggregates into a live **"Gemini API usage"** item: real tokens used vs a user-set **token budget** (e.g. 1M/month), plus an **estimated cost** = real tokens × published paid-tier price, labeled "est. at paid-tier rates" (the free tier is rate-limited, not dollar-billed, so the $ figure is an estimate, not a real charge). Burn rate is real. When projected usage nears the budget, the decision engine can emit `topup_now`, which runs a real Prava sandbox payment (merchant = Google/Gemini, scoped amount). This is the app monitoring its own consumption — no seeded data.
   - **Demo fixtures** (`fixtures.py`): one seeded item for the domain-renewal execution flavor (no registrar account), e.g. a "domain expires in 3 days" item, **clearly labeled as seeded** in the UI and README. The Prava payment executed on top is fully real (sandbox). Honest framing: detected from a seeded fixture, paid for real in sandbox.

2. **Item store** — SQLite, four tables: `items`, `decisions`, `transactions`, `usage`.

3. **Memory subsystem** (`memory.py`) — gives the agent persistent, cross-session learning. Three memory kinds in a `memory` table:
   - **Preferences** (learned): derived from the user's approve/dismiss/edit actions. E.g. "user always cancels free-trial conversions," "user always keeps dev tools," "user's renew-ahead window is 5 days." Written on every user action, reinforced or decayed over time.
   - **Decision history**: past verdicts + the outcome (approved, dismissed, paid, ignored). Lets the engine avoid re-flagging things the user already ruled on.
   - **Vendor patterns**: per-vendor facts (typical amount, cadence, category) that stabilize noisy receipt parsing.

   *Retrieval* (`recall`): before each decision cycle, select the most relevant memories for the active items and pack them into a bounded token budget (relevance-ranked: preference matches for the item's vendor/category first, then recent decision history, then vendor patterns) — this is the "recall critical memories within a limited context window" concern.
   *Forgetting* (`prune`): staleness TTL (e.g. cancelled-vendor memories expire) + a relevance/recency score; low-value memories are dropped so the store stays small and recall stays sharp. Timely forgetting is explicit, not incidental.

4. **Decision engine** (`decide.py`) — one Gemini call per polling cycle over all active items, behind a provider interface. The prompt includes the recalled memories, so decisions improve across sessions. Structured JSON output per item:
   ```json
   {"item_id": ..., "verdict": "renew_now|topup_now|watch|cancel_candidate", "reasoning": "...", "amount": ...}
   ```
   The engine may also emit lightweight memory writes (new/updated preference or vendor pattern) which `memory.py` persists.

5. **Executor** (`executor.py`) — this is the Prava execution layer, the new workflow built live during the event. It follows Prava's REST API sandbox journey.
   - `renew_now` / `topup_now` (and domain renewal): the agent prepares the payment — creates a Prava **session** (`POST /v1/sessions` with `sk_test_*`) scoped to the merchant/order and an intent/mandate with the amount threshold and `expiresAt`. The dashboard surfaces a **one-tap approval card**; the user approves with a **passkey (Touch ID / Face ID)**. Then the executor polls **Get Payment Result** until credentials are issued, completes the checkout, calls **Report Status** (`APPROVED`/`DECLINED`), and on `completed` logs the transaction (Prava txn id, amount, item, timestamp, spend-limit remaining) and updates item status. This is agent-prepared, human-approved — not silent.
   - **Prava runs against its sandbox** for the demo (`https://sandbox.api.prava.space`, test cards, real WebAuthn passkey prompts, no real money). Real sandbox transaction ids are shown as proof. A local mock exists only as a dev fallback when the sandbox is unreachable, clearly labeled "SIMULATED" in the dashboard and README. Never present a mock id as a real one.
   - `cancel_candidate`: never auto-executed (Prava is a payments layer, not built to sever external contracts; also safer as a product). Creates a pending approval card. User one-taps approve → status `approved_cancel`. Actual cancellation stays a human action outside the app; DueDash tracks the decision and resulting savings.
   - `watch`: no action, re-checked next relevant cycle.
   - Prava decline, session expiry (15-min limit), or amount over the mandate threshold → item status `needs_attention`, surfaced in dashboard, no silent retry (idempotency + no double-charge). Because mandates are `one_time`, each renewal creates a fresh session + passkey approval — there is no standing recurring authorization to reuse.

6. **Dashboard** (React)
   - Mode toggle: Personal / Team.
   - Item list — status, next due date, amount, source badge.
   - Decision feed — verdict + reasoning, chronological.
   - Pending approvals — cancel_candidate cards, approve/dismiss.
   - Transaction log — Prava txn id, amount, item, timestamp, spend-limit remaining. Payment clarity is a judged criterion, so this view is prominent: every agent-initiated payment shows what was charged, against which limit, and the Prava txn id as proof.
   - **What the agent has learned** — a memory panel showing current learned preferences and how they changed a decision (e.g. "skipped flagging Vercel because you always keep it"). Makes the cross-session learning visible, which is the agentic differentiator.
   - **Stats/graphs**: spend under management (personal vs team split), savings (running total from `approved_cancel` items), spend by category (streaming/SaaS/API/domains), spend trend over time (monthly line), top vendors by spend (bar), upcoming renewals (next-30-days list).

## UI / Design system

Visual language inspired by `DESIGN.md` (Dala reference — dark-void, single-violet-accent aesthetic). Dala's source is a marketing landing page; DueDash is a data-dense dashboard, so **tokens carry over, landing-page layout rules do not**.

**Carried over from DESIGN.md:**
- Palette: Void `#000000` canvas, Bone White `#ffffff` primary text, Ash Gray `#9a9a9a` secondary, Silver Mist `#bdbdbd` tertiary, **Electric Iris `#8052ff`** as the single saturated accent (primary buttons, active states, the one "Approve" CTA per card — never multiple filled buttons in proximity), Saffron Spark `#ffb829` reserved for highlight/attention punctuation (e.g. `needs_attention` / `needs_review` badges).
- Type: PPNeueMontreal (fallback Inter), weight 400 for headings (never bold), weight 200 for body copy, weight 600 uppercase for nav/labels. Scale/tracking tokens as defined (`--text-heading-sm` 42px for page titles, `--text-body` 18px, `--text-caption` 12px for table metadata).
- Radius: 24px on cards/buttons/nav, full-pill on tags and small buttons/status chips. Spacing scale in multiples of 6px.
- No shadows, no gradients on UI components, no browser-default link blue.

**Adapted for dashboard use (deviations from Dala, and why):**
- **Cards are allowed** for item rows, stat tiles, approval cards, and the memory panel — Dala's "no card containers" rule fits a spacious marketing page, not a data dashboard. Cards stay flat: no border, no shadow, separated by a subtle background-tint step (e.g. `#0a0a0a`/`#111` on `#000000`) rather than a stroke or elevation.
- **Density is comfortable, not spacious** — dashboard views (item list, transaction log, stats grid) show many rows/tiles per viewport; Dala's "one or two elements per viewport" doesn't apply outside a hero/landing context.
- **No particle constellation hero** — that's Dala's landing-page brand mark, irrelevant to an operating dashboard. The signature visual moment here is the **passkey approval card** (the money-move moment) and the **stats/graphs row** (the payoff moment) — those get the visual weight instead.
- Charts (spend trend, category breakdown, top vendors) use the accent palette (Electric Iris primary series, Saffron Spark for a second series/highlight, Ash Gray/Silver Mist for gridlines/muted series) rather than a generic chart-library palette.

**Key screens:** Item list (personal/team toggle), Decision feed, Pending approvals (the passkey-tap moment — highest visual priority), Transaction log (payment-clarity view), Memory panel, Stats/graphs dashboard.

## Data model (SQLite)

- `items`: id, vendor, amount, type, mode(personal|team), source(gmail|usage_meter|fixture), due_date/threshold, status, dedupe_key(vendor+billing_cycle), created_at, updated_at.
- `decisions`: id, item_id (fk), verdict, reasoning, amount, created_at.
- `transactions`: id, item_id (fk), prava_txn_id, amount, status(real|simulated), spend_limit_remaining, created_at.
- `usage`: id, ts, model, prompt_tokens, candidates_tokens, total_tokens, est_cost. Written by the usage meter on every Gemini call; aggregated into the "Gemini API usage" item.
- `memory`: id, kind(preference|decision_history|vendor_pattern), scope(vendor/category/global), content, weight, last_used_at, created_at. Weight + last_used_at drive relevance-ranked recall and TTL/staleness pruning.

## Workflow

**Onboarding (once):** get a free Gemini API key from Google AI Studio (aistudio.google.com — Google login, create key, no billing); sign up at dashboard.prava.space (self-serve sandbox, no wait), create `sk_test_*`/`pk_test_*` keys, add the app's frontend domain to allowed domains, and enroll a sandbox test card; set spend controls (mandate amount, checkout quota) in the Prava Pay owner dashboard; connect throwaway Gmail (OAuth) — same account, personal vs team split by label/rules.

**Poll cycle (perceive):** collectors run on schedule → normalize into `Item` → upsert by `(vendor, billing_cycle)` dedupe key (update existing row, never duplicate) → items with ambiguous extraction get status `needs_review` and are held out of the decision engine until the user confirms manually.

**Recall:** for the active items, `memory.recall` selects relevant preferences, decision history, and vendor patterns and packs them into a bounded token budget.

**Decision pass (decide):** one Gemini call per cycle over all active items (new items + items nearing due_date/threshold + stale watch items past re-check window), with recalled memories in the prompt → verdict + reasoning stored per item. Any memory writes the engine emits are persisted.

**Execution (act):** as described in Executor above — the agent prepares positive-commerce transactions through Prava; each one moves money only after a passkey approval and within the mandate/spend limit; cancellation stays human-approved.

**Review + learn:** user opens dashboard, sees stats + transaction proof + pending approvals + the memory panel, and approves/dismisses. Each action is written back to `memory` as a reinforced/decayed preference, closing the learning loop. A periodic `memory.prune` drops stale/low-weight memories.

## Error handling

- Ambiguous Gmail parse → `needs_review`, never silently guessed.
- Prava failure/limit hit → `needs_attention`, no auto-retry.
- Dedup by `(vendor, billing_cycle)` prevents duplicate items across poll cycles.
- Demo fixtures are always labeled seeded in the UI; the real/simulated flag on the transaction reflects whether the Prava call hit sandbox or the local mock.

## Submission requirements checklist (Agentic Commerce Hackathon)

- [ ] Apply on Devfolio, get accepted, RSVP within 3 days, join Discord (mandatory).
- [ ] Get a free Gemini API key from Google AI Studio for the decision engine.
- [x] Confirmed sandbox exists (self-serve, `sk_test_*`/`pk_test_*`, `https://sandbox.api.prava.space`, test cards). Sign up at dashboard.prava.space and create keys.
- [ ] Create throwaway Gmail + seed it with realistic subscription receipts (personal + team) for the demo.
- [ ] Wire the usage meter (real Gemini token tracking vs budget + est. cost) for the API-credit flow.
- [ ] Add one seeded domain-renewal fixture, clearly labeled.
- [ ] During the event: build the Prava execution layer as the new workflow; disclose the pre-event base repo as the starting point.
- [ ] Working demo showing the agent completing a transaction via Prava, with the passkey approval, txn id, and spend limit visible.
- [ ] Clearly label any simulated (non-sandbox / seeded) items and transactions in UI and README.

## Out of scope for this pass

- Bank/UPI statement parsing (no clean API without an aggregator, cut).
- Vendor-side OpenAI-usage and Namecheap-domain collectors (need a paid OpenAI key / registrar account the user lacks). API-credit burn is instead sourced real from DueDash's own Gemini usage meter; domain is a labeled fixture.
- AWS Cost Explorer (heavier IAM setup, cut).
- Autonomous cancellation execution (Prava isn't built for severing external contracts; stays human-approved).
- Driving a real merchant's website to renew (browser automation / merchant integration — Prava lists this as coming soon). Execution is a scoped, passkey-approved Prava sandbox payment to a named merchant + amount.
- If the Prava sandbox is unreachable, the executor falls back to a local mock clearly marked SIMULATED rather than faking a live result.
