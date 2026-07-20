# DueDash Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build DueDash — an autonomous recurring-cost agent (perceive → recall → decide → act → learn) that detects subscriptions/API spend via Gmail and a self-metered Gemini usage tracker, decides verdicts with Gemini informed by persistent memory, and executes renewals/top-ups through Prava's sandbox REST API with mandatory passkey approval — for the Prava Agentic Commerce Hackathon.

**Architecture:** FastAPI + SQLite backend running collectors → ingest → memory recall → Gemini decision engine → Prava executor, orchestrated by an APScheduler cycle with a manual override. React + Vite frontend dashboard consuming a small REST API, styled per the spec's adapted DESIGN.md tokens.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy 2.0, APScheduler, httpx, `google-genai`, `google-api-python-client` + `google-auth-oauthlib` (Gmail), pytest + respx. React 18, TypeScript, Vite, recharts, vitest + @testing-library/react.

## Global Constraints

- Backend persistence is SQLite via SQLAlchemy only — no other DB.
- LLM is Gemini only, behind a provider interface (`GeminiClient` protocol) — never call a vendor SDK directly from business logic.
- Prava integration uses the **REST API / SDK sandbox path** (`https://sandbox.api.prava.space`, `sk_test_*`/`pk_test_*`) — never the CLI/MCP path (live-only, no sandbox).
- Every Prava payment follows: create session → user passkey approval (frontend, out of backend's control) → poll `get_payment_result` → `report_status` → log transaction. Never silently autonomous.
- Cancellation is never auto-executed — always a human-approved action (`approve_cancel`/`dismiss_cancel`).
- Ambiguous Gmail parses (no amount extracted) get `needs_review` status — never guessed.
- Any transaction not from a real Prava sandbox response must have `status="simulated"` and be visibly labeled `SIMULATED` in the UI — never presented as real.
- Domain and OpenAI-usage detection are out of scope — team-mode "API credit" detection comes from DueDash's own Gemini usage meter (real), and one domain item comes from a clearly `source="fixture"` seeded collector.
- UI tokens per the spec's adapted DESIGN.md section: Void `#000000` canvas, Electric Iris `#8052ff` as the single accent (max one filled button per view), Bone White/Ash Gray/Silver Mist text hierarchy, Saffron Spark `#ffb829` for attention/highlight only, PPNeueMontreal (fallback Inter) weight 400 headings / weight 200 body, 24px radius, no shadows/borders on cards.

## Prerequisites (Day 0 — not implementation tasks)

Do these once, before Task 1, outside this plan:
1. Create a free Gemini API key at aistudio.google.com (Google login, no billing).
2. Sign up at dashboard.prava.space, create `sk_test_*`/`pk_test_*` sandbox keys, add your frontend's local dev origin to allowed domains.
3. Create a throwaway Gmail account (not your main one) and a Google Cloud OAuth client (Desktop app type) with the Gmail API enabled, download `gmail_client_secret.json`.
4. Copy these into `backend/.env` (created in Task 1) once it exists.

---

### Task 1: Backend project scaffold

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/main.py`
- Create: `backend/.env.example`
- Create: `backend/tests/__init__.py`
- Test: `backend/tests/test_main.py`

**Interfaces:**
- Produces: `settings` (a `Settings` instance in `app.config`) with fields `database_url: str`, `gemini_api_key: str`, `gemini_token_budget_monthly: int`, `prava_secret_key: str`, `prava_publishable_key: str`, `prava_base_url: str`, `spend_limit: float`, `poll_interval_seconds: int`, `frontend_origin: str`. Produces `app: FastAPI` in `app.main` with a `GET /health` route.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_main.py
from fastapi.testclient import TestClient
from app.main import app


def test_health_check_returns_ok():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_main.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app'`

- [ ] **Step 3: Write minimal implementation**

```toml
# backend/pyproject.toml
[project]
name = "duedash-backend"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.111",
  "uvicorn[standard]>=0.30",
  "sqlalchemy>=2.0",
  "pydantic>=2.7",
  "pydantic-settings>=2.3",
  "apscheduler>=3.10",
  "httpx>=0.27",
  "google-genai>=0.1.0",
  "google-api-python-client>=2.130.0",
  "google-auth-oauthlib>=1.2.0",
  "google-auth-httplib2>=0.2.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.2", "pytest-mock>=3.14", "respx>=0.21"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

```python
# backend/app/config.py
from __future__ import annotations
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./duedash.db"
    gemini_api_key: str = ""
    gemini_token_budget_monthly: int = 1_000_000
    prava_secret_key: str = ""
    prava_publishable_key: str = ""
    prava_base_url: str = "https://sandbox.api.prava.space"
    spend_limit: float = 100.0
    poll_interval_seconds: int = 120
    frontend_origin: str = "http://localhost:5173"

    class Config:
        env_file = ".env"


settings = Settings()
```

```python
# backend/app/main.py
from __future__ import annotations
from fastapi import FastAPI

app = FastAPI(title="DueDash")


@app.get("/health")
def health():
    return {"status": "ok"}
```

```bash
# backend/.env.example
DATABASE_URL=sqlite:///./duedash.db
GEMINI_API_KEY=your-gemini-key-here
GEMINI_TOKEN_BUDGET_MONTHLY=1000000
PRAVA_SECRET_KEY=sk_test_your-key-here
PRAVA_PUBLISHABLE_KEY=pk_test_your-key-here
PRAVA_BASE_URL=https://sandbox.api.prava.space
SPEND_LIMIT=100.0
POLL_INTERVAL_SECONDS=120
FRONTEND_ORIGIN=http://localhost:5173
```

`backend/tests/__init__.py` and `backend/app/__init__.py` are both empty files.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pip install -e ".[dev]" && pytest tests/test_main.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/pyproject.toml backend/app/__init__.py backend/app/config.py backend/app/main.py backend/.env.example backend/tests/__init__.py backend/tests/test_main.py
git commit -m "feat: scaffold FastAPI backend with health check"
```

---

### Task 2: Data model — SQLAlchemy models

**Files:**
- Create: `backend/app/models.py`
- Create: `backend/app/db.py`
- Create: `backend/tests/conftest.py`
- Test: `backend/tests/test_models.py`

**Interfaces:**
- Consumes: `settings.database_url` from Task 1.
- Produces: `Base` (declarative base), `Item`, `Decision`, `Transaction`, `Usage`, `Memory` ORM classes in `app.models`. `init_db()` and `get_session() -> Session` in `app.db`. Test fixture `db_session` (in-memory SQLite session) in `tests/conftest.py`, reused by all later backend tasks.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.models import Base


@pytest.fixture()
def db_session():
    # check_same_thread=False + StaticPool: Task 17's FastAPI TestClient
    # dispatches sync routes on a threadpool worker thread, different from
    # the pytest thread. Without these, the route thread either can't touch
    # the SQLite connection or gets its own empty in-memory DB.
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def session_factory():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    yield SessionLocal
    engine.dispose()
```

```python
# backend/tests/test_models.py
from datetime import datetime, timedelta
from app.models import Item


def test_create_item_round_trip(db_session):
    item = Item(
        vendor="Netflix",
        amount=15.99,
        type="subscription",
        mode="personal",
        source="gmail",
        due_date=datetime.utcnow() + timedelta(days=5),
        status="active",
        dedupe_key="netflix:2026-08",
    )
    db_session.add(item)
    db_session.commit()

    fetched = db_session.query(Item).filter_by(dedupe_key="netflix:2026-08").one()
    assert fetched.vendor == "Netflix"
    assert fetched.amount == 15.99
    assert fetched.status == "active"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.models'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/models.py
from __future__ import annotations
from datetime import datetime
from sqlalchemy import String, Float, DateTime, Integer, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(primary_key=True)
    vendor: Mapped[str] = mapped_column(String(200))
    amount: Mapped[float] = mapped_column(Float)
    type: Mapped[str] = mapped_column(String(50))
    mode: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(20))
    due_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active")
    dedupe_key: Mapped[str] = mapped_column(String(300), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    decisions: Mapped[list["Decision"]] = relationship(back_populates="item")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="item")


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    verdict: Mapped[str] = mapped_column(String(30))
    reasoning: Mapped[str] = mapped_column(Text)
    amount: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    item: Mapped["Item"] = relationship(back_populates="decisions")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    prava_txn_id: Mapped[str] = mapped_column(String(100))
    amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20))
    spend_limit_remaining: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    item: Mapped["Item"] = relationship(back_populates="transactions")


class Usage(Base):
    __tablename__ = "usage"

    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    model: Mapped[str] = mapped_column(String(50))
    prompt_tokens: Mapped[int] = mapped_column(Integer)
    candidates_tokens: Mapped[int] = mapped_column(Integer)
    total_tokens: Mapped[int] = mapped_column(Integer)
    est_cost: Mapped[float] = mapped_column(Float)


class Memory(Base):
    __tablename__ = "memory"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    scope: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
```

```python
# backend/app/db.py
from __future__ import annotations
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.config import settings
from app.models import Base

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/models.py backend/app/db.py backend/tests/conftest.py backend/tests/test_models.py
git commit -m "feat: add SQLAlchemy models for items, decisions, transactions, usage, memory"
```

---

### Task 3: Collector interface — `CollectedItem` + `Collector` protocol

**Files:**
- Create: `backend/app/collectors/__init__.py`
- Create: `backend/app/collectors/base.py`
- Test: `backend/tests/collectors/test_base.py`
- Create: `backend/tests/collectors/__init__.py`

**Interfaces:**
- Produces: `CollectedItem` dataclass (`vendor: str, amount: float | None, type: str, mode: str, source: str, due_date: datetime | None, dedupe_key: str, ambiguous: bool = False`) and `Collector` protocol (`.collect() -> list[CollectedItem]`) in `app.collectors.base`. Every later collector (Task 5, 6, 7) implements this protocol.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/collectors/test_base.py
from app.collectors.base import CollectedItem, Collector


class FakeCollector:
    def collect(self) -> list[CollectedItem]:
        return [CollectedItem(
            vendor="Spotify", amount=9.99, type="subscription", mode="personal",
            source="gmail", due_date=None, dedupe_key="spotify:2026-08",
        )]


def test_collected_item_defaults_ambiguous_to_false():
    item = CollectedItem(
        vendor="Spotify", amount=9.99, type="subscription", mode="personal",
        source="gmail", due_date=None, dedupe_key="spotify:2026-08",
    )
    assert item.ambiguous is False


def test_fake_collector_satisfies_protocol():
    collector: Collector = FakeCollector()
    results = collector.collect()
    assert len(results) == 1
    assert results[0].vendor == "Spotify"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/collectors/test_base.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.collectors'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/collectors/base.py
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class CollectedItem:
    vendor: str
    amount: float | None
    type: str
    mode: str
    source: str
    due_date: datetime | None
    dedupe_key: str
    ambiguous: bool = False


class Collector(Protocol):
    def collect(self) -> list[CollectedItem]:
        ...
```

`backend/app/collectors/__init__.py` and `backend/tests/collectors/__init__.py` are both empty files.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/collectors/test_base.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/collectors/__init__.py backend/app/collectors/base.py backend/tests/collectors/__init__.py backend/tests/collectors/test_base.py
git commit -m "feat: add CollectedItem dataclass and Collector protocol"
```

---

### Task 4: Ingest — dedupe upsert logic

**Files:**
- Create: `backend/app/ingest.py`
- Test: `backend/tests/test_ingest.py`

**Interfaces:**
- Consumes: `CollectedItem` from Task 3, `Item` model from Task 2.
- Produces: `upsert_collected_item(session: Session, collected: CollectedItem) -> Item` in `app.ingest`, used by Task 16's `run_cycle`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_ingest.py
from datetime import datetime, timedelta
from app.collectors.base import CollectedItem
from app.ingest import upsert_collected_item
from app.models import Item


def test_upsert_creates_new_item(db_session):
    collected = CollectedItem(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=5),
        dedupe_key="netflix:2026-08",
    )
    item = upsert_collected_item(db_session, collected)
    assert item.id is not None
    assert db_session.query(Item).count() == 1


def test_upsert_updates_existing_item_same_dedupe_key(db_session):
    first = CollectedItem(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow(), dedupe_key="netflix:2026-08",
    )
    upsert_collected_item(db_session, first)

    second = CollectedItem(
        vendor="Netflix", amount=17.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=30),
        dedupe_key="netflix:2026-08",
    )
    upsert_collected_item(db_session, second)

    assert db_session.query(Item).count() == 1
    updated = db_session.query(Item).filter_by(dedupe_key="netflix:2026-08").one()
    assert updated.amount == 17.99


def test_upsert_flags_ambiguous_as_needs_review(db_session):
    collected = CollectedItem(
        vendor="Unknown Vendor", amount=None, type="subscription", mode="personal",
        source="gmail", due_date=None, dedupe_key="unknown:2026-08", ambiguous=True,
    )
    item = upsert_collected_item(db_session, collected)
    assert item.status == "needs_review"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_ingest.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.ingest'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/ingest.py
from __future__ import annotations
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models import Item
from app.collectors.base import CollectedItem

_TERMINAL_STATUSES = ("approved_cancel", "renewed", "topped_up")


def upsert_collected_item(session: Session, collected: CollectedItem) -> Item:
    existing = session.execute(
        select(Item).where(Item.dedupe_key == collected.dedupe_key)
    ).scalar_one_or_none()

    computed_status = "needs_review" if collected.ambiguous or collected.amount is None else "active"

    if existing is not None:
        existing.amount = collected.amount if collected.amount is not None else existing.amount
        existing.due_date = collected.due_date
        if existing.status not in _TERMINAL_STATUSES:
            existing.status = computed_status
        session.commit()
        return existing

    item = Item(
        vendor=collected.vendor,
        amount=collected.amount or 0.0,
        type=collected.type,
        mode=collected.mode,
        source=collected.source,
        due_date=collected.due_date,
        status=computed_status,
        dedupe_key=collected.dedupe_key,
    )
    session.add(item)
    session.commit()
    return item
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_ingest.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/ingest.py backend/tests/test_ingest.py
git commit -m "feat: add dedupe upsert logic for collected items"
```

---

### Task 5: Gmail collector — receipt parsing + OAuth setup

**Files:**
- Create: `backend/app/collectors/gmail.py`
- Create: `backend/app/collectors/gmail_auth.py`
- Test: `backend/tests/collectors/test_gmail.py`

**Interfaces:**
- Consumes: `CollectedItem` from Task 3.
- Produces: `parse_receipt_email(vendor: str, body: str, received_at: datetime) -> CollectedItem`, `GmailClient` protocol (`.search_receipts(query: str) -> list[dict]`), `GmailCollector` (implements `Collector`) in `app.collectors.gmail`. `get_credentials()`, `build_gmail_service()`, `RealGmailClient` in `app.collectors.gmail_auth` (infra — exercised manually, not unit tested; requires the throwaway Gmail OAuth consent from Prerequisites).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/collectors/test_gmail.py
from datetime import datetime
from app.collectors.gmail import parse_receipt_email, GmailCollector


def test_parse_receipt_extracts_amount_and_date():
    body = "Your Netflix subscription renews on August 15, 2026 for $15.99."
    item = parse_receipt_email("Netflix", body, datetime(2026, 7, 15))
    assert item.amount == 15.99
    assert item.due_date.strftime("%Y-%m-%d") == "2026-08-15"
    assert item.mode == "personal"
    assert item.ambiguous is False


def test_parse_receipt_flags_missing_amount_as_ambiguous():
    body = "Thanks for your recent purchase!"
    item = parse_receipt_email("Some Vendor", body, datetime(2026, 7, 15))
    assert item.amount is None
    assert item.ambiguous is True


def test_parse_receipt_routes_dev_vendor_to_team_mode():
    body = "Your GitHub invoice: $4.00 due on August 1, 2026."
    item = parse_receipt_email("GitHub", body, datetime(2026, 7, 1))
    assert item.mode == "team"


class FakeGmailClient:
    def search_receipts(self, query: str) -> list[dict]:
        return [
            {"from": "Netflix", "body": "renews on August 15, 2026 for $15.99.", "date": "2026-07-15T00:00:00"},
        ]


def test_gmail_collector_collects_from_client():
    collector = GmailCollector(FakeGmailClient())
    items = collector.collect()
    assert len(items) == 1
    assert items[0].vendor == "Netflix"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/collectors/test_gmail.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.collectors.gmail'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/collectors/gmail.py
from __future__ import annotations
import re
from datetime import datetime
from typing import Protocol
from app.collectors.base import CollectedItem

AMOUNT_RE = re.compile(r"\$\s?(\d+\.\d{2})")
DATE_RE = re.compile(r"(?:renews?|due|expires?) on ([A-Za-z]+ \d{1,2}, \d{4})", re.IGNORECASE)
TEAM_VENDOR_HINTS = {"github", "vercel", "aws", "namecheap", "godaddy", "digitalocean", "openai"}


class GmailClient(Protocol):
    def search_receipts(self, query: str) -> list[dict]:
        ...


def parse_receipt_email(vendor: str, body: str, received_at: datetime) -> CollectedItem:
    amount_match = AMOUNT_RE.search(body)
    date_match = DATE_RE.search(body)

    amount = float(amount_match.group(1)) if amount_match else None
    due_date = None
    if date_match:
        try:
            due_date = datetime.strptime(date_match.group(1), "%B %d, %Y")
        except ValueError:
            due_date = None

    mode = "team" if vendor.lower() in TEAM_VENDOR_HINTS else "personal"
    billing_cycle = received_at.strftime("%Y-%m")

    return CollectedItem(
        vendor=vendor,
        amount=amount,
        type="subscription",
        mode=mode,
        source="gmail",
        due_date=due_date,
        dedupe_key=f"{vendor.lower()}:{billing_cycle}",
        ambiguous=amount is None,
    )


class GmailCollector:
    def __init__(self, client: GmailClient):
        self._client = client

    def collect(self) -> list[CollectedItem]:
        messages = self._client.search_receipts("subject:(receipt OR invoice OR renewal OR payment)")
        results = []
        for msg in messages:
            received_at = datetime.fromisoformat(msg["date"])
            results.append(parse_receipt_email(msg["from"], msg["body"], received_at))
        return results
```

```python
# backend/app/collectors/gmail_auth.py
from __future__ import annotations
import base64
import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_PATH = os.environ.get("GMAIL_TOKEN_PATH", "gmail_token.json")
CLIENT_SECRET_PATH = os.environ.get("GMAIL_CLIENT_SECRET_PATH", "gmail_client_secret.json")


def get_credentials() -> Credentials:
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return creds


def build_gmail_service():
    return build("gmail", "v1", credentials=get_credentials())


def _extract_body(payload: dict) -> str:
    if "body" in payload and payload["body"].get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="ignore")
    for part in payload.get("parts", []):
        text = _extract_body(part)
        if text:
            return text
    return ""


class RealGmailClient:
    """Adapts the Gmail API service to the GmailClient protocol. Run manually
    once against the throwaway Gmail account set up in Prerequisites — this
    class is infra, not unit-testable without a live OAuth session."""

    def __init__(self, service):
        self._service = service

    def search_receipts(self, query: str) -> list[dict]:
        result = self._service.users().messages().list(userId="me", q=query, maxResults=50).execute()
        messages = []
        for meta in result.get("messages", []):
            msg = self._service.users().messages().get(userId="me", id=meta["id"], format="full").execute()
            headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
            messages.append({
                "from": headers.get("From", "Unknown"),
                "body": _extract_body(msg["payload"]),
                "date": headers.get("Date", ""),
            })
        return messages
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/collectors/test_gmail.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/collectors/gmail.py backend/app/collectors/gmail_auth.py backend/tests/collectors/test_gmail.py
git commit -m "feat: add Gmail receipt collector and OAuth helper"
```

---

### Task 6: Usage meter collector — real Gemini token tracking

**Files:**
- Create: `backend/app/collectors/usage_meter.py`
- Test: `backend/tests/collectors/test_usage_meter.py`

**Interfaces:**
- Consumes: `Usage` model from Task 2, `CollectedItem` from Task 3.
- Produces: `record_usage(session, model, prompt_tokens, candidates_tokens) -> Usage` and `UsageMeterCollector(session, monthly_token_budget).collect() -> list[CollectedItem]` plus `.remaining_budget_ratio() -> float`, in `app.collectors.usage_meter`. `record_usage` is called by Task 10's decision engine on every Gemini call.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/collectors/test_usage_meter.py
from app.collectors.usage_meter import record_usage, UsageMeterCollector


def test_record_usage_computes_est_cost(db_session):
    usage = record_usage(db_session, model="gemini-2.5-flash", prompt_tokens=1000, candidates_tokens=500)
    assert usage.total_tokens == 1500
    assert round(usage.est_cost, 6) == round((1500 / 1000) * 0.00015, 6)


def test_usage_collector_aggregates_current_month(db_session):
    record_usage(db_session, "gemini-2.5-flash", 500_000, 200_000)
    record_usage(db_session, "gemini-2.5-flash", 100_000, 50_000)

    collector = UsageMeterCollector(db_session, monthly_token_budget=1_000_000)
    items = collector.collect()

    assert len(items) == 1
    assert items[0].vendor == "Gemini API"
    assert items[0].type == "api_credits"
    assert items[0].mode == "team"


def test_usage_collector_remaining_budget_ratio(db_session):
    record_usage(db_session, "gemini-2.5-flash", 800_000, 0)
    collector = UsageMeterCollector(db_session, monthly_token_budget=1_000_000)
    assert collector.remaining_budget_ratio() == 0.2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/collectors/test_usage_meter.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.collectors.usage_meter'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/collectors/usage_meter.py
from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models import Usage
from app.collectors.base import CollectedItem

GEMINI_PAID_RATE_PER_1K_TOKENS = 0.00015  # published Gemini Flash paid-tier rate, USD per 1K tokens


def record_usage(session: Session, model: str, prompt_tokens: int, candidates_tokens: int) -> Usage:
    total_tokens = prompt_tokens + candidates_tokens
    est_cost = (total_tokens / 1000) * GEMINI_PAID_RATE_PER_1K_TOKENS
    usage = Usage(
        ts=datetime.utcnow(), model=model, prompt_tokens=prompt_tokens,
        candidates_tokens=candidates_tokens, total_tokens=total_tokens, est_cost=est_cost,
    )
    session.add(usage)
    session.commit()
    return usage


def _current_month_totals(session: Session) -> tuple[int, float]:
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total_tokens = session.execute(
        select(func.coalesce(func.sum(Usage.total_tokens), 0)).where(Usage.ts >= month_start)
    ).scalar_one()
    est_cost = session.execute(
        select(func.coalesce(func.sum(Usage.est_cost), 0.0)).where(Usage.ts >= month_start)
    ).scalar_one()
    return total_tokens, est_cost


class UsageMeterCollector:
    def __init__(self, session: Session, monthly_token_budget: int):
        self._session = session
        self._budget = monthly_token_budget

    def collect(self) -> list[CollectedItem]:
        total_tokens, est_cost = _current_month_totals(self._session)
        billing_cycle = datetime.utcnow().strftime("%Y-%m")
        return [CollectedItem(
            vendor="Gemini API", amount=round(est_cost, 4), type="api_credits", mode="team",
            source="usage_meter", due_date=None, dedupe_key=f"gemini-usage:{billing_cycle}", ambiguous=False,
        )]

    def remaining_budget_ratio(self) -> float:
        total_tokens, _ = _current_month_totals(self._session)
        if self._budget <= 0:
            return 0.0
        return max(0.0, round(1.0 - (total_tokens / self._budget), 6))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/collectors/test_usage_meter.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/collectors/usage_meter.py backend/tests/collectors/test_usage_meter.py
git commit -m "feat: add real Gemini usage meter collector"
```

---

### Task 7: Domain fixture collector

**Files:**
- Create: `backend/app/collectors/fixtures.py`
- Test: `backend/tests/collectors/test_fixtures.py`

**Interfaces:**
- Consumes: `CollectedItem` from Task 3.
- Produces: `DomainFixtureCollector(vendor, amount, days_until_due).collect() -> list[CollectedItem]` in `app.collectors.fixtures`, always `source="fixture"`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/collectors/test_fixtures.py
from app.collectors.fixtures import DomainFixtureCollector


def test_domain_fixture_collector_returns_labeled_seeded_item():
    collector = DomainFixtureCollector(vendor="Namecheap (demo)", amount=12.98, days_until_due=3)
    items = collector.collect()
    assert len(items) == 1
    item = items[0]
    assert item.source == "fixture"
    assert item.type == "domain"
    assert item.mode == "team"
    assert item.amount == 12.98
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/collectors/test_fixtures.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.collectors.fixtures'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/collectors/fixtures.py
from __future__ import annotations
from datetime import datetime, timedelta
from app.collectors.base import CollectedItem


class DomainFixtureCollector:
    """Seeded demo item for the domain-renewal Prava execution flavor. No
    registrar account is wired up; source="fixture" keeps this visibly
    labeled as seeded rather than presented as a live registrar detection."""

    def __init__(self, vendor: str = "Namecheap (demo)", amount: float = 12.98, days_until_due: int = 3):
        self._vendor = vendor
        self._amount = amount
        self._days_until_due = days_until_due

    def collect(self) -> list[CollectedItem]:
        due_date = datetime.utcnow() + timedelta(days=self._days_until_due)
        return [CollectedItem(
            vendor=self._vendor, amount=self._amount, type="domain", mode="team",
            source="fixture", due_date=due_date,
            dedupe_key=f"domain-fixture:{self._vendor.lower()}", ambiguous=False,
        )]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/collectors/test_fixtures.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/collectors/fixtures.py backend/tests/collectors/test_fixtures.py
git commit -m "feat: add seeded domain fixture collector"
```

---

### Task 8: Memory subsystem — write, reinforce, recall, prune

**Files:**
- Create: `backend/app/memory.py`
- Test: `backend/tests/test_memory.py`

**Interfaces:**
- Consumes: `Memory`, `Item` models from Task 2.
- Produces: `write_memory(session, kind, scope, content, weight=1.0) -> Memory`, `reinforce_memory(session, kind, scope, content) -> Memory`, `recall_memories(session, item, token_budget=500) -> list[Memory]`, `prune_memories(session) -> int` in `app.memory`. `recall_memories` is consumed by Task 16's `run_cycle`; `reinforce_memory` is consumed by Task 9's `record_user_action`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_memory.py
from datetime import datetime, timedelta
from app.memory import write_memory, reinforce_memory, recall_memories, prune_memories
from app.models import Memory, Item


def _make_item(vendor="Netflix", type_="subscription"):
    return Item(
        vendor=vendor, amount=15.99, type=type_, mode="personal", source="gmail",
        due_date=None, status="active", dedupe_key=f"{vendor.lower()}:x",
    )


def test_write_memory_persists(db_session):
    mem = write_memory(db_session, kind="preference", scope="netflix", content="user always keeps this")
    assert mem.id is not None
    assert db_session.query(Memory).count() == 1


def test_reinforce_memory_increases_weight_instead_of_duplicating(db_session):
    write_memory(db_session, "preference", "netflix", "user always keeps this", weight=1.0)
    reinforce_memory(db_session, "preference", "netflix", "user always keeps this")

    assert db_session.query(Memory).count() == 1
    mem = db_session.query(Memory).one()
    assert mem.weight == 1.3


def test_recall_prioritizes_vendor_scoped_memory_over_global(db_session):
    item = _make_item(vendor="Netflix")
    db_session.add(item)
    db_session.commit()

    write_memory(db_session, "preference", "global", "generic note", weight=1.0)
    write_memory(db_session, "preference", "netflix", "user always keeps Netflix", weight=1.0)

    recalled = recall_memories(db_session, item, token_budget=500)

    assert recalled[0].scope == "netflix"


def test_recall_respects_token_budget(db_session):
    item = _make_item(vendor="Netflix")
    db_session.add(item)
    db_session.commit()

    write_memory(db_session, "preference", "netflix", "x" * 3000, weight=2.0)
    write_memory(db_session, "preference", "netflix", "short note", weight=1.0)

    recalled = recall_memories(db_session, item, token_budget=10)

    total_chars = sum(len(m.content) for m in recalled)
    assert total_chars <= 40


def test_prune_removes_stale_low_weight_memories(db_session):
    mem = write_memory(db_session, "vendor_pattern", "spotify", "typically $9.99 monthly", weight=0.2)
    mem.last_used_at = datetime.utcnow() - timedelta(days=200)
    db_session.commit()

    removed = prune_memories(db_session)

    assert removed == 1
    assert db_session.query(Memory).count() == 0


def test_prune_keeps_stale_but_high_weight_memories(db_session):
    mem = write_memory(db_session, "vendor_pattern", "aws", "usually $40/mo", weight=2.5)
    mem.last_used_at = datetime.utcnow() - timedelta(days=200)
    db_session.commit()

    removed = prune_memories(db_session)

    assert removed == 0
    assert db_session.query(Memory).count() == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_memory.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.memory'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/memory.py
from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models import Memory, Item

STALENESS_DAYS = 90
MIN_WEIGHT_TO_KEEP = 0.15
DECAY_PER_DAY = 0.01


def write_memory(session: Session, kind: str, scope: str, content: str, weight: float = 1.0) -> Memory:
    memory = Memory(
        kind=kind, scope=scope, content=content, weight=weight,
        last_used_at=datetime.utcnow(), created_at=datetime.utcnow(),
    )
    session.add(memory)
    session.commit()
    return memory


def reinforce_memory(session: Session, kind: str, scope: str, content: str) -> Memory:
    existing = session.execute(
        select(Memory).where(Memory.kind == kind, Memory.scope == scope, Memory.content == content)
    ).scalar_one_or_none()
    if existing is not None:
        existing.weight = min(3.0, existing.weight + 0.3)
        existing.last_used_at = datetime.utcnow()
        session.commit()
        return existing
    return write_memory(session, kind, scope, content)


def recall_memories(session: Session, item: Item, token_budget: int = 500) -> list[Memory]:
    vendor_scope = item.vendor.lower()
    category_scope = item.type

    candidates = session.execute(
        select(Memory).order_by(Memory.weight.desc(), Memory.last_used_at.desc())
    ).scalars().all()

    def relevance(mem: Memory) -> tuple[int, float]:
        if mem.scope.lower() == vendor_scope:
            priority = 0
        elif mem.scope == category_scope:
            priority = 1
        elif mem.scope == "global":
            priority = 2
        else:
            priority = 3
        return (priority, -mem.weight)

    ranked = sorted(candidates, key=relevance)

    selected: list[Memory] = []
    used_chars = 0
    char_budget = token_budget * 4
    for mem in ranked:
        cost = len(mem.content)
        if used_chars + cost > char_budget:
            continue
        selected.append(mem)
        used_chars += cost

    for mem in selected:
        mem.last_used_at = datetime.utcnow()
    session.commit()

    return selected


def prune_memories(session: Session) -> int:
    cutoff = datetime.utcnow() - timedelta(days=STALENESS_DAYS)
    stale_candidates = session.execute(select(Memory).where(Memory.last_used_at < cutoff)).scalars().all()

    removed = 0
    for mem in stale_candidates:
        days_unused = (datetime.utcnow() - mem.last_used_at).days
        decayed_weight = mem.weight - (DECAY_PER_DAY * days_unused)
        if decayed_weight < MIN_WEIGHT_TO_KEEP:
            session.delete(mem)
            removed += 1
        else:
            mem.weight = decayed_weight
    session.commit()
    return removed
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_memory.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/memory.py backend/tests/test_memory.py
git commit -m "feat: add memory subsystem with relevance-ranked recall and staleness pruning"
```

---

### Task 9: Learning hook — translate user actions into preference memory

**Files:**
- Create: `backend/app/learning.py`
- Test: `backend/tests/test_learning.py`

**Interfaces:**
- Consumes: `reinforce_memory` from Task 8, `Item` model from Task 2.
- Produces: `record_user_action(session, item, action: str) -> None` in `app.learning`, where `action ∈ {"approved_cancel", "dismissed_cancel", "approved_payment"}`. Consumed by Task 14's cancellation flow.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_learning.py
from app.learning import record_user_action
from app.models import Item, Memory


def _make_notion_item():
    return Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="cancel_candidate", dedupe_key="notion:x",
    )


def test_record_user_action_writes_preference_memory(db_session):
    item = _make_notion_item()
    db_session.add(item)
    db_session.commit()

    record_user_action(db_session, item, "dismissed_cancel")

    mem = db_session.query(Memory).one()
    assert mem.scope == "notion"
    assert "keeps Notion" in mem.content


def test_record_user_action_reinforces_on_repeat(db_session):
    item = _make_notion_item()
    db_session.add(item)
    db_session.commit()

    record_user_action(db_session, item, "dismissed_cancel")
    record_user_action(db_session, item, "dismissed_cancel")

    assert db_session.query(Memory).count() == 1
    mem = db_session.query(Memory).one()
    assert mem.weight == 1.3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_learning.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.learning'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/learning.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.models import Item
from app.memory import reinforce_memory


def record_user_action(session: Session, item: Item, action: str) -> None:
    vendor_scope = item.vendor.lower()

    if action == "approved_cancel":
        content = f"user cancels {item.vendor} when flagged as unused"
    elif action == "dismissed_cancel":
        content = f"user keeps {item.vendor} even when flagged as unused"
    elif action == "approved_payment":
        content = f"user approves renewals for {item.vendor} without hesitation"
    else:
        raise ValueError(f"unknown action: {action}")

    reinforce_memory(session, kind="preference", scope=vendor_scope, content=content)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_learning.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/learning.py backend/tests/test_learning.py
git commit -m "feat: translate user approve/dismiss actions into learned preferences"
```

---

### Task 10: Decision engine — Gemini provider with key-rotation behind an interface

**Amendment note:** `backend/app/config.py` was amended (commit `aa72cf7`, after Task 5) to add `gemini_api_keys: str = ""` (comma-separated) and `Settings.gemini_key_list() -> list[str]` — falls back to `[gemini_api_key]` if `gemini_api_keys` is unset. This task's `RealGeminiClient` takes `api_keys: list[str]` (plural) from that helper, not a single key, so a quota/rate-limit hit on one key rotates to the next instead of stalling the whole decision cycle.

**Files:**
- Create: `backend/app/decision_engine.py`
- Test: `backend/tests/test_decision_engine.py`

**Interfaces:**
- Consumes: `record_usage` from Task 6, `Item`/`Memory` models from Task 2, `settings.gemini_key_list()` from `app.config`.
- Produces: `DecisionInput(item, memories)`, `DecisionOutput(item_id, verdict, reasoning, amount)` dataclasses, `GeminiClient` protocol (`.generate(prompt) -> tuple[str, int, int]`), `GeminiDecisionProvider(client, session, model_name).decide(decision_inputs: list[DecisionInput]) -> list[DecisionOutput]`, `GeminiKeyPool(api_keys: list[str])` with `.current_key()`, `.rotate() -> str`, `.size() -> int`, and `RealGeminiClient(api_keys, model_name)` (infra adapter for the `google-genai` SDK, rotates through `GeminiKeyPool` on quota errors) in `app.decision_engine`. `GeminiKeyPool` is pure logic and unit-tested directly; `RealGeminiClient` is infra (like `RealGmailClient` in Task 5) and not unit-tested against the live API. Consumed by Task 11 (persistence) and Task 16 (`run_cycle`).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_decision_engine.py
import json
import pytest
from app.decision_engine import GeminiDecisionProvider, DecisionInput, DecisionOutput
from app.models import Item


class FakeGeminiClient:
    def __init__(self, responses: list[str]):
        self._responses = responses
        self._calls = 0

    def generate(self, prompt: str) -> tuple[str, int, int]:
        text = self._responses[self._calls]
        self._calls += 1
        return text, 120, 40


def _make_item(vendor="Netflix", status="active"):
    return Item(
        vendor=vendor, amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=None, status=status, dedupe_key=f"{vendor.lower()}:x",
    )


def test_decide_parses_valid_json_response(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps({"verdict": "renew_now", "reasoning": "due soon, always renewed", "amount": 15.99})
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    outputs = provider.decide([DecisionInput(item=item, memories=[])])

    assert outputs == [DecisionOutput(item_id=item.id, verdict="renew_now", reasoning="due soon, always renewed", amount=15.99)]


def test_decide_records_usage(db_session):
    from app.models import Usage
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps({"verdict": "watch", "reasoning": "not due yet", "amount": 15.99})
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    provider.decide([DecisionInput(item=item, memories=[])])

    assert db_session.query(Usage).count() == 1
    usage = db_session.query(Usage).one()
    assert usage.prompt_tokens == 120
    assert usage.candidates_tokens == 40


def test_decide_rejects_invalid_verdict(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps({"verdict": "delete_forever", "reasoning": "bad", "amount": 1.0})
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    with pytest.raises(ValueError):
        provider.decide([DecisionInput(item=item, memories=[])])


def test_key_pool_starts_on_first_key():
    from app.decision_engine import GeminiKeyPool
    pool = GeminiKeyPool(["key-a", "key-b", "key-c"])
    assert pool.current_key() == "key-a"
    assert pool.size() == 3


def test_key_pool_rotate_advances_and_wraps():
    from app.decision_engine import GeminiKeyPool
    pool = GeminiKeyPool(["key-a", "key-b"])
    assert pool.rotate() == "key-b"
    assert pool.current_key() == "key-b"
    assert pool.rotate() == "key-a"


def test_key_pool_rejects_empty_key_list():
    from app.decision_engine import GeminiKeyPool
    with pytest.raises(ValueError):
        GeminiKeyPool([])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_decision_engine.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.decision_engine'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/decision_engine.py
from __future__ import annotations
import json
from dataclasses import dataclass
from typing import Protocol
from sqlalchemy.orm import Session
from app.models import Item, Memory
from app.collectors.usage_meter import record_usage

VALID_VERDICTS = {"renew_now", "topup_now", "watch", "cancel_candidate"}


@dataclass
class DecisionInput:
    item: Item
    memories: list[Memory]


@dataclass
class DecisionOutput:
    item_id: int
    verdict: str
    reasoning: str
    amount: float


def _build_prompt(decision_input: DecisionInput) -> str:
    item = decision_input.item
    memory_lines = "\n".join(f"- ({m.kind}/{m.scope}) {m.content}" for m in decision_input.memories) or "(none)"
    return (
        "You are a recurring-cost decision agent. Given one tracked item and relevant "
        "memories of past user behavior, decide its verdict.\n\n"
        f"Item: vendor={item.vendor}, amount={item.amount}, type={item.type}, "
        f"mode={item.mode}, due_date={item.due_date}, status={item.status}\n\n"
        f"Relevant memories:\n{memory_lines}\n\n"
        "Respond with strict JSON: "
        '{"verdict": "renew_now|topup_now|watch|cancel_candidate", "reasoning": "...", "amount": <number>}'
    )


def _parse_response(item_id: int, raw_text: str) -> DecisionOutput:
    data = json.loads(raw_text)
    verdict = data["verdict"]
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"invalid verdict from model: {verdict}")
    return DecisionOutput(item_id=item_id, verdict=verdict, reasoning=data["reasoning"], amount=float(data["amount"]))


class GeminiClient(Protocol):
    def generate(self, prompt: str) -> tuple[str, int, int]:
        ...


class GeminiDecisionProvider:
    def __init__(self, client: GeminiClient, session: Session, model_name: str = "gemini-2.5-flash"):
        self._client = client
        self._session = session
        self._model_name = model_name

    def decide(self, decision_inputs: list[DecisionInput]) -> list[DecisionOutput]:
        outputs = []
        for decision_input in decision_inputs:
            prompt = _build_prompt(decision_input)
            text, prompt_tokens, candidates_tokens = self._client.generate(prompt)
            record_usage(self._session, self._model_name, prompt_tokens, candidates_tokens)
            outputs.append(_parse_response(decision_input.item.id, text))
        return outputs


class GeminiKeyPool:
    """Pure round-robin rotation over a list of Gemini API keys. Unit-tested
    directly since it has no external dependency."""

    def __init__(self, api_keys: list[str]):
        if not api_keys:
            raise ValueError("GeminiKeyPool requires at least one API key")
        self._keys = list(api_keys)
        self._index = 0

    def current_key(self) -> str:
        return self._keys[self._index]

    def rotate(self) -> str:
        self._index = (self._index + 1) % len(self._keys)
        return self.current_key()

    def size(self) -> int:
        return len(self._keys)


class RealGeminiClient:
    """Adapts the google-genai SDK to the GeminiClient protocol, rotating
    through a GeminiKeyPool on quota/rate-limit errors so one exhausted key
    doesn't stall the decision cycle. Requires Gemini API keys from
    Prerequisites; not unit-tested against the live API."""

    def __init__(self, api_keys: list[str], model_name: str = "gemini-2.5-flash"):
        from google import genai
        self._genai_module = genai
        self._pool = GeminiKeyPool(api_keys)
        self._model_name = model_name
        self._client = genai.Client(api_key=self._pool.current_key())

    def _is_quota_error(self, exc: Exception) -> bool:
        message = str(exc)
        return "RESOURCE_EXHAUSTED" in message or "429" in message

    def generate(self, prompt: str) -> tuple[str, int, int]:
        attempts = 0
        last_exc: Exception | None = None
        while attempts < self._pool.size():
            try:
                response = self._client.models.generate_content(model=self._model_name, contents=prompt)
                usage = response.usage_metadata
                return response.text, usage.prompt_token_count, usage.candidates_token_count
            except Exception as exc:
                if not self._is_quota_error(exc):
                    raise
                last_exc = exc
                next_key = self._pool.rotate()
                self._client = self._genai_module.Client(api_key=next_key)
                attempts += 1
        raise RuntimeError("all Gemini API keys exhausted") from last_exc
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_decision_engine.py -v`
Expected: PASS (6 tests: 3 decide/usage/verdict + 3 GeminiKeyPool)

- [ ] **Step 5: Commit**

```bash
git add backend/app/decision_engine.py backend/tests/test_decision_engine.py
git commit -m "feat: add Gemini decision engine with key-rotation on quota errors"
```

---

### Task 11: Decision persistence — save Decision rows, update item status

**Files:**
- Create: `backend/app/decisions.py`
- Test: `backend/tests/test_decisions.py`

**Interfaces:**
- Consumes: `DecisionOutput` from Task 10, `Item`/`Decision` models from Task 2.
- Produces: `persist_decision(session, output: DecisionOutput) -> Decision` in `app.decisions`. Consumed by Task 16's `run_cycle`.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_decisions.py
from app.decisions import persist_decision
from app.decision_engine import DecisionOutput
from app.models import Item, Decision


def test_persist_decision_creates_row_and_updates_item_status(db_session):
    item = Item(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=None, status="active", dedupe_key="netflix:x",
    )
    db_session.add(item)
    db_session.commit()

    output = DecisionOutput(item_id=item.id, verdict="renew_now", reasoning="due soon", amount=15.99)
    persist_decision(db_session, output)

    assert db_session.query(Decision).count() == 1
    refreshed = db_session.get(Item, item.id)
    assert refreshed.status == "pending_payment"


def test_persist_decision_cancel_candidate_status(db_session):
    item = Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="active", dedupe_key="notion:x",
    )
    db_session.add(item)
    db_session.commit()

    output = DecisionOutput(item_id=item.id, verdict="cancel_candidate", reasoning="unused 60 days", amount=8.0)
    persist_decision(db_session, output)

    refreshed = db_session.get(Item, item.id)
    assert refreshed.status == "cancel_candidate"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_decisions.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.decisions'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/decisions.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.models import Item, Decision
from app.decision_engine import DecisionOutput

VERDICT_TO_ITEM_STATUS = {
    "renew_now": "pending_payment",
    "topup_now": "pending_payment",
    "watch": "active",
    "cancel_candidate": "cancel_candidate",
}


def persist_decision(session: Session, output: DecisionOutput) -> Decision:
    decision = Decision(item_id=output.item_id, verdict=output.verdict, reasoning=output.reasoning, amount=output.amount)
    session.add(decision)

    item = session.get(Item, output.item_id)
    item.status = VERDICT_TO_ITEM_STATUS[output.verdict]

    session.commit()
    return decision
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_decisions.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/decisions.py backend/tests/test_decisions.py
git commit -m "feat: persist decisions and update item status by verdict"
```

---

### Task 12: Prava REST client — sandbox session/result/report-status

**Files:**
- Create: `backend/app/prava_client.py`
- Test: `backend/tests/test_prava_client.py`

**Interfaces:**
- Produces: `PravaSession(session_id, iframe_url, status)`, `PravaPaymentResult(status, token, dynamic_cvv)` dataclasses; `PravaClientProtocol` (`.create_session`, `.get_payment_result`, `.report_status`, `.revoke_session`); `PravaClient(secret_key, base_url)` implementing it, in `app.prava_client`. Consumed by Task 13's executor.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_prava_client.py
import json
import respx
import httpx
from app.prava_client import PravaClient


@respx.mock
def test_create_session_returns_parsed_session():
    respx.post("https://sandbox.api.prava.space/v1/sessions").mock(
        return_value=httpx.Response(200, json={
            "session_id": "sess_abc123",
            "iframe_url": "https://sandbox.collect.prava.space/sess_abc123",
            "status": "created",
        })
    )
    client = PravaClient(secret_key="sk_test_xxx")

    session = client.create_session(merchant="Namecheap (demo)", amount=12.98, order_ref="item-42")

    assert session.session_id == "sess_abc123"
    assert session.status == "created"


@respx.mock
def test_get_payment_result_returns_credentials_when_awaiting_result():
    respx.get("https://sandbox.api.prava.space/v1/sessions/sess_abc123/result").mock(
        return_value=httpx.Response(200, json={"status": "awaiting_result", "token": "tok_xyz", "dynamic_cvv": "123"})
    )
    client = PravaClient(secret_key="sk_test_xxx")

    result = client.get_payment_result("sess_abc123")

    assert result.status == "awaiting_result"
    assert result.token == "tok_xyz"


@respx.mock
def test_report_status_posts_outcome():
    route = respx.post("https://sandbox.api.prava.space/v1/sessions/sess_abc123/report-status").mock(
        return_value=httpx.Response(200, json={})
    )
    client = PravaClient(secret_key="sk_test_xxx")

    client.report_status("sess_abc123", "APPROVED")

    assert route.called
    sent_body = json.loads(route.calls.last.request.content)
    assert sent_body == {"status": "APPROVED"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_prava_client.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.prava_client'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/prava_client.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol
import httpx


@dataclass
class PravaSession:
    session_id: str
    iframe_url: str
    status: str


@dataclass
class PravaPaymentResult:
    status: str
    token: str | None
    dynamic_cvv: str | None


class PravaClientProtocol(Protocol):
    def create_session(self, merchant: str, amount: float, order_ref: str) -> PravaSession: ...
    def get_payment_result(self, session_id: str) -> PravaPaymentResult: ...
    def report_status(self, session_id: str, outcome: str) -> None: ...
    def revoke_session(self, session_id: str) -> None: ...


class PravaClient:
    def __init__(self, secret_key: str, base_url: str = "https://sandbox.api.prava.space"):
        self._client = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {secret_key}"}, timeout=15.0)

    def create_session(self, merchant: str, amount: float, order_ref: str) -> PravaSession:
        response = self._client.post("/v1/sessions", json={"merchant": merchant, "amount": amount, "order_ref": order_ref})
        response.raise_for_status()
        data = response.json()
        return PravaSession(session_id=data["session_id"], iframe_url=data["iframe_url"], status=data["status"])

    def get_payment_result(self, session_id: str) -> PravaPaymentResult:
        response = self._client.get(f"/v1/sessions/{session_id}/result")
        response.raise_for_status()
        data = response.json()
        return PravaPaymentResult(status=data["status"], token=data.get("token"), dynamic_cvv=data.get("dynamic_cvv"))

    def report_status(self, session_id: str, outcome: str) -> None:
        response = self._client.post(f"/v1/sessions/{session_id}/report-status", json={"status": outcome})
        response.raise_for_status()

    def revoke_session(self, session_id: str) -> None:
        response = self._client.post(f"/v1/sessions/{session_id}/revoke")
        response.raise_for_status()

    def close(self) -> None:
        self._client.close()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pip install -e ".[dev]" && pytest tests/test_prava_client.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/prava_client.py backend/tests/test_prava_client.py
git commit -m "feat: add Prava sandbox REST client"
```

---

### Task 13: Executor — prepare payment, complete payment after passkey approval

**Files:**
- Create: `backend/app/executor.py`
- Test: `backend/tests/test_executor.py`

**Interfaces:**
- Consumes: `PravaClientProtocol`, `PravaSession`, `PravaPaymentResult` from Task 12; `Item`/`Transaction` models from Task 2.
- Produces: `PaymentDeclinedError`, `prepare_payment(prava, session, item, spend_limit) -> dict`, `complete_payment(prava, session, item, prava_session_id, spend_limit) -> Transaction` in `app.executor`. Consumed by Task 17's routes.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_executor.py
import pytest
from app.executor import prepare_payment, complete_payment, PaymentDeclinedError
from app.prava_client import PravaSession, PravaPaymentResult
from app.models import Item, Transaction


class FakePrava:
    def __init__(self, result_status="awaiting_result", token="tok_xyz"):
        self._result_status = result_status
        self._token = token
        self.reported = []

    def create_session(self, merchant, amount, order_ref):
        return PravaSession(session_id="sess_abc", iframe_url="https://sandbox.collect.prava.space/sess_abc", status="created")

    def get_payment_result(self, session_id):
        return PravaPaymentResult(status=self._result_status, token=self._token, dynamic_cvv="123" if self._token else None)

    def report_status(self, session_id, outcome):
        self.reported.append((session_id, outcome))

    def revoke_session(self, session_id):
        pass


def _make_item(amount=15.99, type_="subscription"):
    return Item(
        vendor="Netflix", amount=amount, type=type_, mode="personal", source="gmail",
        due_date=None, status="pending_payment", dedupe_key="netflix:x",
    )


def test_prepare_payment_creates_prava_session_and_marks_awaiting_passkey(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    result = prepare_payment(FakePrava(), db_session, item)

    assert result["session_id"] == "sess_abc"
    assert item.status == "awaiting_passkey"


def test_prepare_payment_rejects_amount_over_spend_limit(db_session):
    item = _make_item(amount=500.0)
    db_session.add(item)
    db_session.commit()

    with pytest.raises(PaymentDeclinedError):
        prepare_payment(FakePrava(), db_session, item, spend_limit=100.0)

    assert item.status == "needs_attention"


def test_complete_payment_logs_real_transaction_on_success(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    fake = FakePrava(result_status="awaiting_result", token="tok_xyz")
    txn = complete_payment(fake, db_session, item, "sess_abc", spend_limit=100.0)

    assert txn.status == "real"
    assert txn.prava_txn_id == "sess_abc"
    assert item.status == "renewed"
    assert fake.reported == [("sess_abc", "APPROVED")]
    assert db_session.query(Transaction).count() == 1


def test_complete_payment_marks_needs_attention_on_missing_token(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    fake = FakePrava(result_status="failed", token=None)

    with pytest.raises(PaymentDeclinedError):
        complete_payment(fake, db_session, item, "sess_abc", spend_limit=100.0)

    assert item.status == "needs_attention"
    assert fake.reported == [("sess_abc", "DECLINED")]


def test_complete_payment_marks_topped_up_for_api_credits(db_session):
    item = _make_item(amount=20.0, type_="api_credits")
    db_session.add(item)
    db_session.commit()

    complete_payment(FakePrava(), db_session, item, "sess_abc", spend_limit=100.0)

    assert item.status == "topped_up"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_executor.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.executor'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/executor.py
from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import Item, Transaction
from app.prava_client import PravaClientProtocol

SPEND_LIMIT_DEFAULT = 100.0


class PaymentDeclinedError(Exception):
    pass


def prepare_payment(prava: PravaClientProtocol, session: Session, item: Item, spend_limit: float = SPEND_LIMIT_DEFAULT) -> dict:
    """Creates the Prava session for a renew_now/topup_now item. Returns the
    iframe_url the frontend opens for the user's passkey-approved card entry.
    Does not move money — that only happens once complete_payment() runs
    after the user finishes the passkey flow."""
    if item.amount > spend_limit:
        item.status = "needs_attention"
        session.commit()
        raise PaymentDeclinedError(f"amount {item.amount} exceeds spend limit {spend_limit}")

    prava_session = prava.create_session(merchant=item.vendor, amount=item.amount, order_ref=f"item-{item.id}")
    item.status = "awaiting_passkey"
    session.commit()
    return {"session_id": prava_session.session_id, "iframe_url": prava_session.iframe_url}


def complete_payment(prava: PravaClientProtocol, session: Session, item: Item, prava_session_id: str, spend_limit: float = SPEND_LIMIT_DEFAULT) -> Transaction:
    """Called after the frontend reports the user completed the passkey +
    card-entry flow. Polls for credentials, reports the outcome, and logs
    the transaction. On decline, marks needs_attention rather than retrying."""
    result = prava.get_payment_result(prava_session_id)

    if result.status != "awaiting_result" or result.token is None:
        prava.report_status(prava_session_id, "DECLINED")
        item.status = "needs_attention"
        session.commit()
        raise PaymentDeclinedError(f"unexpected payment result status: {result.status}")

    prava.report_status(prava_session_id, "APPROVED")

    txn = Transaction(
        item_id=item.id, prava_txn_id=prava_session_id, amount=item.amount, status="real",
        spend_limit_remaining=spend_limit - item.amount, created_at=datetime.utcnow(),
    )
    session.add(txn)
    item.status = "renewed" if item.type != "api_credits" else "topped_up"
    session.commit()
    return txn
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_executor.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/executor.py backend/tests/test_executor.py
git commit -m "feat: add Prava executor with passkey-gated payment flow"
```

---

### Task 14: Cancellation flow — human-approved approve/dismiss

**Files:**
- Create: `backend/app/cancellation.py`
- Test: `backend/tests/test_cancellation.py`

**Interfaces:**
- Consumes: `record_user_action` from Task 9, `Item` model from Task 2.
- Produces: `approve_cancel(session, item) -> Item`, `dismiss_cancel(session, item) -> Item` in `app.cancellation`. Consumed by Task 17's routes.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_cancellation.py
from app.cancellation import approve_cancel, dismiss_cancel
from app.models import Item, Memory


def _make_cancel_candidate():
    return Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="cancel_candidate", dedupe_key="notion:x",
    )


def test_approve_cancel_updates_status_and_records_memory(db_session):
    item = _make_cancel_candidate()
    db_session.add(item)
    db_session.commit()

    approve_cancel(db_session, item)

    assert item.status == "approved_cancel"
    mem = db_session.query(Memory).one()
    assert "cancels Notion" in mem.content


def test_dismiss_cancel_reactivates_item_and_records_memory(db_session):
    item = _make_cancel_candidate()
    db_session.add(item)
    db_session.commit()

    dismiss_cancel(db_session, item)

    assert item.status == "active"
    mem = db_session.query(Memory).one()
    assert "keeps Notion" in mem.content
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_cancellation.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.cancellation'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/cancellation.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.models import Item
from app.learning import record_user_action


def approve_cancel(session: Session, item: Item) -> Item:
    item.status = "approved_cancel"
    session.commit()
    record_user_action(session, item, "approved_cancel")
    return item


def dismiss_cancel(session: Session, item: Item) -> Item:
    item.status = "active"
    session.commit()
    record_user_action(session, item, "dismissed_cancel")
    return item
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_cancellation.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/cancellation.py backend/tests/test_cancellation.py
git commit -m "feat: add human-approved cancellation flow"
```

---

### Task 15: Stats aggregation

**Files:**
- Create: `backend/app/stats.py`
- Test: `backend/tests/test_stats.py`

**Interfaces:**
- Consumes: `Item` model from Task 2.
- Produces: `spend_under_management(session) -> dict`, `total_savings(session) -> float`, `spend_by_category(session) -> dict`, `top_vendors_by_spend(session, limit=5) -> list[dict]`, `upcoming_renewals(session, days=30) -> list[dict]` in `app.stats`. Consumed by Task 17's `/stats` route.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_stats.py
from datetime import datetime, timedelta
from app.models import Item
from app.stats import spend_under_management, total_savings, spend_by_category, top_vendors_by_spend, upcoming_renewals


def _item(vendor, amount, type_, mode, status="active", due_date=None):
    return Item(
        vendor=vendor, amount=amount, type=type_, mode=mode, source="gmail",
        due_date=due_date, status=status, dedupe_key=f"{vendor.lower()}:{type_}",
    )


def test_spend_under_management_splits_by_mode(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal"),
        _item("GitHub", 4.0, "subscription", "team"),
    ])
    db_session.commit()

    result = spend_under_management(db_session)

    assert result == {"personal": 15.99, "team": 4.0, "total": 19.99}


def test_total_savings_sums_only_approved_cancel_items(db_session):
    db_session.add_all([
        _item("Notion", 8.0, "subscription", "personal", status="approved_cancel"),
        _item("Netflix", 15.99, "subscription", "personal", status="active"),
    ])
    db_session.commit()

    assert total_savings(db_session) == 8.0


def test_spend_by_category_groups_by_type(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal"),
        _item("Gemini API", 2.5, "api_credits", "team"),
    ])
    db_session.commit()

    result = spend_by_category(db_session)

    assert result == {"subscription": 15.99, "api_credits": 2.5}


def test_top_vendors_by_spend_orders_descending(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal"),
        _item("AWS", 40.0, "subscription", "team"),
    ])
    db_session.commit()

    result = top_vendors_by_spend(db_session, limit=5)

    assert result[0]["vendor"] == "AWS"
    assert result[1]["vendor"] == "Netflix"


def test_upcoming_renewals_filters_within_window(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal", due_date=datetime.utcnow() + timedelta(days=5)),
        _item("Domain", 12.98, "domain", "team", due_date=datetime.utcnow() + timedelta(days=60)),
    ])
    db_session.commit()

    result = upcoming_renewals(db_session, days=30)

    assert len(result) == 1
    assert result[0]["vendor"] == "Netflix"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_stats.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.stats'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/stats.py
from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models import Item


def spend_under_management(session: Session) -> dict:
    personal = session.execute(
        select(func.coalesce(func.sum(Item.amount), 0.0)).where(Item.mode == "personal", Item.status.notin_(["approved_cancel"]))
    ).scalar_one()
    team = session.execute(
        select(func.coalesce(func.sum(Item.amount), 0.0)).where(Item.mode == "team", Item.status.notin_(["approved_cancel"]))
    ).scalar_one()
    return {"personal": round(personal, 2), "team": round(team, 2), "total": round(personal + team, 2)}


def total_savings(session: Session) -> float:
    total = session.execute(
        select(func.coalesce(func.sum(Item.amount), 0.0)).where(Item.status == "approved_cancel")
    ).scalar_one()
    return round(total, 2)


def spend_by_category(session: Session) -> dict:
    rows = session.execute(
        select(Item.type, func.sum(Item.amount)).where(Item.status.notin_(["approved_cancel"])).group_by(Item.type)
    ).all()
    return {category: round(amount, 2) for category, amount in rows}


def top_vendors_by_spend(session: Session, limit: int = 5) -> list[dict]:
    rows = session.execute(
        select(Item.vendor, func.sum(Item.amount))
        .where(Item.status.notin_(["approved_cancel"]))
        .group_by(Item.vendor)
        .order_by(func.sum(Item.amount).desc())
        .limit(limit)
    ).all()
    return [{"vendor": vendor, "amount": round(amount, 2)} for vendor, amount in rows]


def upcoming_renewals(session: Session, days: int = 30) -> list[dict]:
    cutoff = datetime.utcnow() + timedelta(days=days)
    rows = session.execute(
        select(Item).where(Item.due_date.is_not(None), Item.due_date <= cutoff, Item.status.notin_(["approved_cancel"]))
        .order_by(Item.due_date.asc())
    ).scalars().all()
    return [{"vendor": item.vendor, "amount": item.amount, "due_date": item.due_date.isoformat()} for item in rows]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_stats.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/stats.py backend/tests/test_stats.py
git commit -m "feat: add stats aggregation for dashboard"
```

---

### Task 16: Cycle orchestration + scheduler

**Files:**
- Create: `backend/app/cycle.py`
- Create: `backend/app/scheduler.py`
- Test: `backend/tests/test_cycle.py`
- Test: `backend/tests/test_scheduler.py`

**Interfaces:**
- Consumes: `Collector` from Task 3, `upsert_collected_item` from Task 4, `recall_memories` from Task 8, `GeminiDecisionProvider`/`DecisionInput` from Task 10, `persist_decision` from Task 11.
- Produces: `run_cycle(session, collectors: list[Collector], decision_provider) -> dict` in `app.cycle`. `CycleScheduler(collectors_factory, decision_provider_factory, session_factory, interval_seconds).start()/.run_now()/.shutdown()` in `app.scheduler`, where `collectors_factory: Callable[[Session], list[Collector]]` and `decision_provider_factory: Callable[[Session], GeminiDecisionProvider]` are both called fresh per cycle (never bind a collector to a stale session). Consumed by Task 17's `main.py` lifespan and `/run-now` route.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_cycle.py
import json
from app.cycle import run_cycle
from app.decision_engine import GeminiDecisionProvider
from app.collectors.fixtures import DomainFixtureCollector
from app.models import Item, Decision


class FakeGeminiClient:
    def generate(self, prompt: str):
        return json.dumps({"verdict": "renew_now", "reasoning": "due soon", "amount": 12.98}), 100, 30


def test_run_cycle_ingests_and_decides(db_session):
    collectors = [DomainFixtureCollector(vendor="Namecheap (demo)", amount=12.98, days_until_due=3)]
    provider = GeminiDecisionProvider(FakeGeminiClient(), db_session)

    result = run_cycle(db_session, collectors, provider)

    assert result["ingested"] == 1
    assert result["decisions_made"] == 1
    assert db_session.query(Item).count() == 1
    assert db_session.query(Decision).count() == 1


def test_run_cycle_is_idempotent_on_repeated_collection(db_session):
    collectors = [DomainFixtureCollector(vendor="Namecheap (demo)", amount=12.98, days_until_due=3)]
    provider = GeminiDecisionProvider(FakeGeminiClient(), db_session)

    run_cycle(db_session, collectors, provider)
    run_cycle(db_session, collectors, provider)

    assert db_session.query(Item).count() == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_cycle.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.cycle'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/cycle.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.collectors.base import Collector
from app.ingest import upsert_collected_item
from app.memory import recall_memories
from app.decision_engine import GeminiDecisionProvider, DecisionInput
from app.decisions import persist_decision
from app.models import Item


def run_cycle(session: Session, collectors: list[Collector], decision_provider: GeminiDecisionProvider) -> dict:
    """One perceive -> recall -> decide cycle. Execution (the Prava payment)
    is a separate, user-triggered step gated by passkey approval — this
    cycle only produces verdicts, it never moves money."""
    ingested = 0
    for collector in collectors:
        for collected in collector.collect():
            upsert_collected_item(session, collected)
            ingested += 1

    active_items = session.query(Item).filter(Item.status.in_(["active", "pending_payment", "needs_attention"])).all()

    decision_inputs = [DecisionInput(item=item, memories=recall_memories(session, item)) for item in active_items]

    decisions_made = 0
    if decision_inputs:
        outputs = decision_provider.decide(decision_inputs)
        for output in outputs:
            persist_decision(session, output)
            decisions_made += 1

    return {"ingested": ingested, "decisions_made": decisions_made}
```

```python
# backend/app/scheduler.py
from __future__ import annotations
from typing import Callable
from sqlalchemy.orm import Session
from apscheduler.schedulers.background import BackgroundScheduler
from app.cycle import run_cycle
from app.collectors.base import Collector


class CycleScheduler:
    def __init__(
        self,
        collectors_factory: Callable[[Session], list[Collector]],
        decision_provider_factory: Callable[[Session], "GeminiDecisionProvider"],
        session_factory: Callable[[], Session],
        interval_seconds: int = 120,
    ):
        self._collectors_factory = collectors_factory
        self._decision_provider_factory = decision_provider_factory
        self._session_factory = session_factory
        self._scheduler = BackgroundScheduler()
        self._interval_seconds = interval_seconds

    def _run_once(self) -> dict:
        session = self._session_factory()
        try:
            collectors = self._collectors_factory(session)
            provider = self._decision_provider_factory(session)
            return run_cycle(session, collectors, provider)
        finally:
            session.close()

    def start(self) -> None:
        self._scheduler.add_job(self._run_once, "interval", seconds=self._interval_seconds, id="duedash_cycle")
        self._scheduler.start()

    def run_now(self) -> dict:
        return self._run_once()

    def shutdown(self) -> None:
        self._scheduler.shutdown(wait=False)
```

```python
# backend/tests/test_scheduler.py
import json
from app.scheduler import CycleScheduler
from app.collectors.fixtures import DomainFixtureCollector
from app.decision_engine import GeminiDecisionProvider
from app.models import Item


class FakeGeminiClient:
    def generate(self, prompt: str):
        return json.dumps({"verdict": "watch", "reasoning": "not due yet", "amount": 12.98}), 80, 20


def test_run_now_executes_cycle_synchronously(session_factory):
    collectors_factory = lambda session: [DomainFixtureCollector(days_until_due=20)]
    decision_factory = lambda session: GeminiDecisionProvider(FakeGeminiClient(), session)
    scheduler = CycleScheduler(collectors_factory, decision_factory, session_factory)

    result = scheduler.run_now()

    assert result["ingested"] == 1
    assert result["decisions_made"] == 1

    verify_session = session_factory()
    assert verify_session.query(Item).count() == 1
    verify_session.close()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_cycle.py tests/test_scheduler.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/cycle.py backend/app/scheduler.py backend/tests/test_cycle.py backend/tests/test_scheduler.py
git commit -m "feat: add perceive-recall-decide cycle and scheduler with manual override"
```

---

### Task 17: FastAPI routes — wire everything into the API

**Files:**
- Modify: `backend/app/main.py` (replace Task 1's minimal version)
- Modify: `backend/tests/conftest.py` (add env defaults before app import)
- Test: `backend/tests/test_routes.py`

**Interfaces:**
- Consumes: everything from Tasks 2–16.
- Produces: `get_db` FastAPI dependency and routes `GET /health`, `GET /items`, `GET /decisions`, `GET /transactions`, `GET /memory`, `GET /stats`, `POST /items/{id}/approve-cancel`, `POST /items/{id}/dismiss-cancel`, `POST /items/{id}/prepare-payment`, `POST /items/{id}/confirm-payment`, `POST /run-now` in `app.main`. Consumed by the frontend's `api.ts` (Task 19).

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_routes.py
from fastapi.testclient import TestClient
from app.main import app, get_db
from app.models import Item


def _override_get_db(db_session):
    def _get_db():
        yield db_session
    return _get_db


def test_health_check():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_items_returns_seeded_items(db_session):
    app.dependency_overrides[get_db] = _override_get_db(db_session)
    item = Item(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=None, status="active", dedupe_key="netflix:x",
    )
    db_session.add(item)
    db_session.commit()

    with TestClient(app) as client:
        response = client.get("/items")

    app.dependency_overrides.clear()
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["vendor"] == "Netflix"


def test_approve_cancel_endpoint_updates_status(db_session):
    app.dependency_overrides[get_db] = _override_get_db(db_session)
    item = Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="cancel_candidate", dedupe_key="notion:x",
    )
    db_session.add(item)
    db_session.commit()

    with TestClient(app) as client:
        response = client.post(f"/items/{item.id}/approve-cancel")

    app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == {"status": "approved_cancel"}


def test_stats_endpoint_returns_aggregates(db_session):
    app.dependency_overrides[get_db] = _override_get_db(db_session)
    item = Item(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=None, status="active", dedupe_key="netflix:x",
    )
    db_session.add(item)
    db_session.commit()

    with TestClient(app) as client:
        response = client.get("/stats")

    app.dependency_overrides.clear()
    assert response.json()["spend_under_management"]["personal"] == 15.99
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_routes.py -v`
Expected: FAIL — `test_list_items_returns_seeded_items` 404s (route doesn't exist yet)

- [ ] **Step 3: Write minimal implementation**

Prepend to `backend/tests/conftest.py` (before the existing fixtures):

```python
import os
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("PRAVA_SECRET_KEY", "sk_test_dummy")
os.environ.setdefault("PRAVA_PUBLISHABLE_KEY", "pk_test_dummy")
os.environ.setdefault("FRONTEND_ORIGIN", "http://localhost:5173")
```

```python
# backend/app/main.py
from __future__ import annotations
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.config import settings
from app.db import init_db, get_session
from app.models import Item, Decision, Transaction, Memory
from app.stats import spend_under_management, total_savings, spend_by_category, top_vendors_by_spend, upcoming_renewals
from app.cancellation import approve_cancel, dismiss_cancel
from app.executor import prepare_payment, complete_payment, PaymentDeclinedError
from app.prava_client import PravaClient
from app.decision_engine import GeminiDecisionProvider, RealGeminiClient
from app.collectors.fixtures import DomainFixtureCollector
from app.collectors.usage_meter import UsageMeterCollector
from app.scheduler import CycleScheduler

_scheduler: CycleScheduler | None = None
_prava_client = PravaClient(secret_key=settings.prava_secret_key, base_url=settings.prava_base_url)


def _decision_provider_factory(session: Session) -> GeminiDecisionProvider:
    client = RealGeminiClient(api_keys=settings.gemini_key_list())
    return GeminiDecisionProvider(client, session)


def _build_collectors(session: Session) -> list:
    return [DomainFixtureCollector(), UsageMeterCollector(session, monthly_token_budget=settings.gemini_token_budget_monthly)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    init_db()
    _scheduler = CycleScheduler(
        collectors_factory=_build_collectors,
        decision_provider_factory=_decision_provider_factory,
        session_factory=get_session,
        interval_seconds=settings.poll_interval_seconds,
    )
    _scheduler.start()
    yield
    _scheduler.shutdown()


app = FastAPI(title="DueDash", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["*"], allow_headers=["*"])


def get_db():
    session = get_session()
    try:
        yield session
    finally:
        session.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/items")
def list_items(mode: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Item)
    if mode:
        query = query.filter(Item.mode == mode)
    items = query.order_by(Item.due_date.asc().nullslast()).all()
    return [
        {"id": i.id, "vendor": i.vendor, "amount": i.amount, "type": i.type, "mode": i.mode, "source": i.source,
         "due_date": i.due_date.isoformat() if i.due_date else None, "status": i.status}
        for i in items
    ]


@app.get("/decisions")
def list_decisions(db: Session = Depends(get_db)):
    decisions = db.query(Decision).order_by(Decision.created_at.desc()).limit(50).all()
    return [{"id": d.id, "item_id": d.item_id, "verdict": d.verdict, "reasoning": d.reasoning, "amount": d.amount} for d in decisions]


@app.get("/transactions")
def list_transactions(db: Session = Depends(get_db)):
    txns = db.query(Transaction).order_by(Transaction.created_at.desc()).all()
    return [
        {"id": t.id, "item_id": t.item_id, "prava_txn_id": t.prava_txn_id, "amount": t.amount,
         "status": t.status, "spend_limit_remaining": t.spend_limit_remaining}
        for t in txns
    ]


@app.get("/memory")
def list_memory(db: Session = Depends(get_db)):
    memories = db.query(Memory).order_by(Memory.weight.desc()).all()
    return [{"id": m.id, "kind": m.kind, "scope": m.scope, "content": m.content, "weight": m.weight} for m in memories]


@app.get("/stats")
def stats(db: Session = Depends(get_db)):
    return {
        "spend_under_management": spend_under_management(db),
        "savings": total_savings(db),
        "spend_by_category": spend_by_category(db),
        "top_vendors": top_vendors_by_spend(db),
        "upcoming_renewals": upcoming_renewals(db),
    }


@app.post("/items/{item_id}/approve-cancel")
def post_approve_cancel(item_id: int, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    approve_cancel(db, item)
    return {"status": item.status}


@app.post("/items/{item_id}/dismiss-cancel")
def post_dismiss_cancel(item_id: int, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    dismiss_cancel(db, item)
    return {"status": item.status}


@app.post("/items/{item_id}/prepare-payment")
def post_prepare_payment(item_id: int, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    try:
        return prepare_payment(_prava_client, db, item, spend_limit=settings.spend_limit)
    except PaymentDeclinedError as exc:
        raise HTTPException(status_code=402, detail=str(exc))


@app.post("/items/{item_id}/confirm-payment")
def post_confirm_payment(item_id: int, prava_session_id: str, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="item not found")
    try:
        txn = complete_payment(_prava_client, db, item, prava_session_id, spend_limit=settings.spend_limit)
    except PaymentDeclinedError as exc:
        raise HTTPException(status_code=402, detail=str(exc))
    return {"prava_txn_id": txn.prava_txn_id, "amount": txn.amount, "status": txn.status}


@app.post("/run-now")
def post_run_now():
    if _scheduler is None:
        raise HTTPException(status_code=503, detail="scheduler not initialized")
    return _scheduler.run_now()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_routes.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/main.py backend/tests/conftest.py backend/tests/test_routes.py
git commit -m "feat: wire FastAPI routes for items, decisions, transactions, memory, stats"
```

- [ ] **Step 6: Run the full backend test suite**

Run: `cd backend && pytest -v`
Expected: all tests from Tasks 1–17 PASS

---

### Task 18: Frontend scaffold — Vite + React + TS + design tokens + Nav

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/index.html`
- Create: `frontend/src/setupTests.ts`
- Create: `frontend/src/theme.css`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/components/ModeToggle.tsx`
- Create: `frontend/src/components/Nav.tsx`
- Test: `frontend/src/components/Nav.test.tsx`

**Interfaces:**
- Produces: CSS custom properties in `theme.css` (`--color-void`, `--color-electric-iris`, etc. per the spec's adapted DESIGN.md tokens) and `.card`/`.btn-primary`/`.badge-attention` utility classes, consumed by every component in Tasks 20–26. `ModeToggle({mode, onChange})` and `Nav({mode, onModeChange})` components.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/Nav.test.tsx
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Nav } from "./Nav";

describe("Nav", () => {
  it("renders the DueDash wordmark and both mode tabs", () => {
    render(<Nav mode="personal" onModeChange={() => {}} />);
    expect(screen.getByText("DueDash")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Personal" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Team" })).toHaveAttribute("aria-selected", "false");
  });

  it("calls onModeChange with 'team' when the Team tab is clicked", () => {
    const onModeChange = vi.fn();
    render(<Nav mode="personal" onModeChange={onModeChange} />);
    fireEvent.click(screen.getByRole("tab", { name: "Team" }));
    expect(onModeChange).toHaveBeenCalledWith("team");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm install && npm test`
Expected: FAIL — `Cannot find module './Nav'`

- [ ] **Step 3: Write minimal implementation**

```json
// frontend/package.json
{
  "name": "duedash-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "test": "vitest run"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "recharts": "^2.12.7"
  },
  "devDependencies": {
    "@testing-library/jest-dom": "^6.4.6",
    "@testing-library/react": "^16.0.0",
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "jsdom": "^24.1.0",
    "typescript": "^5.5.3",
    "vite": "^5.3.1",
    "vitest": "^2.0.1"
  }
}
```

```ts
// frontend/vite.config.ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/setupTests.ts",
    globals: true,
  },
});
```

```json
// frontend/tsconfig.json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "types": ["vitest/globals", "@testing-library/jest-dom"]
  },
  "include": ["src"]
}
```

```html
<!-- frontend/index.html -->
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>DueDash</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

```ts
// frontend/src/setupTests.ts
import "@testing-library/jest-dom";

// jsdom has no ResizeObserver, but Task 25's recharts ResponsiveContainer
// needs one at mount — without this polyfill, StatsDashboard tests crash
// with "ReferenceError: ResizeObserver is not defined" rather than just
// warning about a 0-size container.
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
```

```css
/* frontend/src/theme.css */
:root {
  --color-void: #000000;
  --color-surface-1: #0a0a0a;
  --color-bone-white: #ffffff;
  --color-ash-gray: #9a9a9a;
  --color-silver-mist: #bdbdbd;
  --color-electric-iris: #8052ff;
  --color-saffron-spark: #ffb829;
  --color-deep-verdant: #15846e;

  --font-sans: 'PPNeueMontreal', Inter, ui-sans-serif, system-ui, -apple-system, sans-serif;

  --text-heading-sm: 42px;
  --text-heading-2xs: 24px;
  --text-body: 18px;
  --text-caption: 12px;
  --text-nav-label: 14px;

  --radius-cards: 24px;
  --radius-buttons: 24px;
  --radius-full: 9999px;

  --space-6: 6px;
  --space-12: 12px;
  --space-18: 18px;
  --space-24: 24px;
  --space-36: 36px;
}

body {
  background: var(--color-void);
  color: var(--color-bone-white);
  font-family: var(--font-sans);
  font-weight: 200;
  font-size: var(--text-body);
  margin: 0;
}

h1, h2, h3 {
  font-weight: 400;
  letter-spacing: -0.04em;
}

.card {
  background: var(--color-surface-1);
  border-radius: var(--radius-cards);
  padding: var(--space-24);
  border: none;
  box-shadow: none;
}

.btn-primary {
  background: var(--color-electric-iris);
  color: var(--color-bone-white);
  border: none;
  border-radius: var(--radius-buttons);
  padding: 14px 16px;
  font-weight: 600;
  text-transform: uppercase;
  font-size: var(--text-nav-label);
  letter-spacing: 0.025em;
  cursor: pointer;
}

.badge-attention {
  color: var(--color-saffron-spark);
  font-size: var(--text-caption);
  text-transform: uppercase;
}
```

```tsx
// frontend/src/components/ModeToggle.tsx
type Mode = "personal" | "team";

interface ModeToggleProps {
  mode: Mode;
  onChange: (mode: Mode) => void;
}

export function ModeToggle({ mode, onChange }: ModeToggleProps) {
  return (
    <div role="tablist" aria-label="Mode">
      <button role="tab" aria-selected={mode === "personal"} onClick={() => onChange("personal")} className={mode === "personal" ? "btn-primary" : ""}>
        Personal
      </button>
      <button role="tab" aria-selected={mode === "team"} onClick={() => onChange("team")} className={mode === "team" ? "btn-primary" : ""}>
        Team
      </button>
    </div>
  );
}
```

```tsx
// frontend/src/components/Nav.tsx
import { ModeToggle } from "./ModeToggle";

type Mode = "personal" | "team";

interface NavProps {
  mode: Mode;
  onModeChange: (mode: Mode) => void;
}

export function Nav({ mode, onModeChange }: NavProps) {
  return (
    <nav>
      <span style={{ color: "var(--color-electric-iris)", fontWeight: 400 }}>DueDash</span>
      <ModeToggle mode={mode} onChange={onModeChange} />
    </nav>
  );
}
```

```tsx
// frontend/src/App.tsx
import { useState } from "react";
import { Nav } from "./components/Nav";
import "./theme.css";

type Mode = "personal" | "team";

export default function App() {
  const [mode, setMode] = useState<Mode>("personal");
  return (
    <div>
      <Nav mode={mode} onModeChange={setMode} />
    </div>
  );
}
```

```tsx
// frontend/src/main.tsx
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/package.json frontend/vite.config.ts frontend/tsconfig.json frontend/index.html frontend/src/setupTests.ts frontend/src/theme.css frontend/src/main.tsx frontend/src/App.tsx frontend/src/components/ModeToggle.tsx frontend/src/components/Nav.tsx frontend/src/components/Nav.test.tsx
git commit -m "feat: scaffold Vite/React frontend with design tokens and Nav"
```

---

### Task 19: API client

**Files:**
- Create: `frontend/src/api.ts`
- Test: `frontend/src/api.test.ts`

**Interfaces:**
- Produces: `ApiItem`, `ApiDecision`, `ApiTransaction`, `ApiMemory`, `ApiStats` types and the `api` object (`listItems`, `listDecisions`, `listTransactions`, `listMemory`, `getStats`, `approveCancel`, `dismissCancel`, `preparePayment`, `confirmPayment`, `runNow`) in `src/api.ts`, matching Task 17's route response shapes exactly. Consumed by every component in Tasks 20–26.

- [ ] **Step 1: Write the failing test**

```ts
// frontend/src/api.test.ts
import { describe, expect, it, vi, beforeEach } from "vitest";
import { api } from "./api";

describe("api client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("listItems fetches from /items and returns parsed JSON", async () => {
    const mockItems = [{ id: 1, vendor: "Netflix", amount: 15.99, type: "subscription", mode: "personal", source: "gmail", due_date: null, status: "active" }];
    global.fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => mockItems }) as unknown as typeof fetch;

    const items = await api.listItems("personal");

    expect(global.fetch).toHaveBeenCalledWith("http://localhost:8000/items?mode=personal", undefined);
    expect(items).toEqual(mockItems);
  });

  it("throws when the response is not ok", async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: false, status: 500 }) as unknown as typeof fetch;

    await expect(api.listItems()).rejects.toThrow("Request to /items failed with status 500");
  });

  it("approveCancel posts to the correct endpoint", async () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "approved_cancel" }) }) as unknown as typeof fetch;

    const result = await api.approveCancel(42);

    expect(global.fetch).toHaveBeenCalledWith("http://localhost:8000/items/42/approve-cancel", { method: "POST" });
    expect(result).toEqual({ status: "approved_cancel" });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './api'`

- [ ] **Step 3: Write minimal implementation**

```ts
// frontend/src/api.ts
const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

export interface ApiItem {
  id: number;
  vendor: string;
  amount: number;
  type: string;
  mode: "personal" | "team";
  source: string;
  due_date: string | null;
  status: string;
}

export interface ApiDecision {
  id: number;
  item_id: number;
  verdict: string;
  reasoning: string;
  amount: number;
}

export interface ApiTransaction {
  id: number;
  item_id: number;
  prava_txn_id: string;
  amount: number;
  status: string;
  spend_limit_remaining: number | null;
}

export interface ApiMemory {
  id: number;
  kind: string;
  scope: string;
  content: string;
  weight: number;
}

export interface ApiStats {
  spend_under_management: { personal: number; team: number; total: number };
  savings: number;
  spend_by_category: Record<string, number>;
  top_vendors: { vendor: string; amount: number }[];
  upcoming_renewals: { vendor: string; amount: number; due_date: string }[];
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    throw new Error(`Request to ${path} failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listItems: (mode?: "personal" | "team") => request<ApiItem[]>(`/items${mode ? `?mode=${mode}` : ""}`),
  listDecisions: () => request<ApiDecision[]>("/decisions"),
  listTransactions: () => request<ApiTransaction[]>("/transactions"),
  listMemory: () => request<ApiMemory[]>("/memory"),
  getStats: () => request<ApiStats>("/stats"),
  approveCancel: (itemId: number) => request<{ status: string }>(`/items/${itemId}/approve-cancel`, { method: "POST" }),
  dismissCancel: (itemId: number) => request<{ status: string }>(`/items/${itemId}/dismiss-cancel`, { method: "POST" }),
  preparePayment: (itemId: number) => request<{ session_id: string; iframe_url: string }>(`/items/${itemId}/prepare-payment`, { method: "POST" }),
  confirmPayment: (itemId: number, pravaSessionId: string) =>
    request<{ prava_txn_id: string; amount: number; status: string }>(
      `/items/${itemId}/confirm-payment?prava_session_id=${encodeURIComponent(pravaSessionId)}`,
      { method: "POST" }
    ),
  runNow: () => request<{ ingested: number; decisions_made: number }>("/run-now", { method: "POST" }),
};
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/api.ts frontend/src/api.test.ts
git commit -m "feat: add typed API client for backend routes"
```

---

### Task 20: ItemList component

**Files:**
- Create: `frontend/src/components/ItemList.tsx`
- Test: `frontend/src/components/ItemList.test.tsx`

**Interfaces:**
- Consumes: `ApiItem` from Task 19.
- Produces: `ItemList({items})` in `src/components/ItemList.tsx`. Consumed by `App.tsx` in Task 26.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/ItemList.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ItemList } from "./ItemList";
import type { ApiItem } from "../api";

const baseItem: ApiItem = {
  id: 1, vendor: "Netflix", amount: 15.99, type: "subscription", mode: "personal",
  source: "gmail", due_date: "2026-08-15T00:00:00", status: "active",
};

describe("ItemList", () => {
  it("shows an empty state when there are no items", () => {
    render(<ItemList items={[]} />);
    expect(screen.getByText("No items yet.")).toBeInTheDocument();
  });

  it("renders vendor, amount, and status for each item", () => {
    render(<ItemList items={[baseItem]} />);
    expect(screen.getByText("Netflix")).toBeInTheDocument();
    expect(screen.getByText("$15.99")).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
  });

  it("marks fixture-sourced items as seeded demo data", () => {
    render(<ItemList items={[{ ...baseItem, source: "fixture" }]} />);
    expect(screen.getByText(/SEEDED DEMO/)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './ItemList'`

- [ ] **Step 3: Write minimal implementation**

```tsx
// frontend/src/components/ItemList.tsx
import type { ApiItem } from "../api";

interface ItemListProps {
  items: ApiItem[];
}

const STATUS_LABELS: Record<string, string> = {
  active: "Active",
  needs_review: "Needs review",
  needs_attention: "Needs attention",
  pending_payment: "Pending payment",
  awaiting_passkey: "Awaiting approval",
  cancel_candidate: "Cancel candidate",
  approved_cancel: "Cancelled",
  renewed: "Renewed",
  topped_up: "Topped up",
};

export function ItemList({ items }: ItemListProps) {
  if (items.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>No items yet.</p>;
  }

  return (
    <ul style={{ listStyle: "none", padding: 0 }}>
      {items.map((item) => (
        <li key={item.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <strong>{item.vendor}</strong>
            <span>${item.amount.toFixed(2)}</span>
          </div>
          <div style={{ color: "var(--color-ash-gray)", fontSize: "var(--text-caption)" }}>
            {item.due_date ? `Due ${new Date(item.due_date).toLocaleDateString()}` : "No due date"}
            {" · "}
            <span className={item.status === "needs_attention" || item.status === "needs_review" ? "badge-attention" : ""}>
              {STATUS_LABELS[item.status] ?? item.status}
            </span>
            {item.source === "fixture" && <span className="badge-attention"> · SEEDED DEMO</span>}
          </div>
        </li>
      ))}
    </ul>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/ItemList.tsx frontend/src/components/ItemList.test.tsx
git commit -m "feat: add ItemList component with seeded-demo labeling"
```

---

### Task 21: DecisionFeed component

**Files:**
- Create: `frontend/src/components/DecisionFeed.tsx`
- Test: `frontend/src/components/DecisionFeed.test.tsx`

**Interfaces:**
- Consumes: `ApiDecision` from Task 19.
- Produces: `DecisionFeed({decisions})` in `src/components/DecisionFeed.tsx`. Consumed by `App.tsx` in Task 26.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/DecisionFeed.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DecisionFeed } from "./DecisionFeed";
import type { ApiDecision } from "../api";

describe("DecisionFeed", () => {
  it("shows an empty state when there are no decisions", () => {
    render(<DecisionFeed decisions={[]} />);
    expect(screen.getByText("No decisions yet.")).toBeInTheDocument();
  });

  it("renders verdict and reasoning for each decision", () => {
    const decision: ApiDecision = { id: 1, item_id: 1, verdict: "renew_now", reasoning: "due in 3 days, always renewed", amount: 15.99 };
    render(<DecisionFeed decisions={[decision]} />);
    expect(screen.getByText("renew now")).toBeInTheDocument();
    expect(screen.getByText("due in 3 days, always renewed")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './DecisionFeed'`

- [ ] **Step 3: Write minimal implementation**

```tsx
// frontend/src/components/DecisionFeed.tsx
import type { ApiDecision } from "../api";

interface DecisionFeedProps {
  decisions: ApiDecision[];
}

export function DecisionFeed({ decisions }: DecisionFeedProps) {
  if (decisions.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>No decisions yet.</p>;
  }

  return (
    <ul style={{ listStyle: "none", padding: 0 }}>
      {decisions.map((decision) => (
        <li key={decision.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <strong style={{ color: "var(--color-electric-iris)" }}>{decision.verdict.replace("_", " ")}</strong>
          <p style={{ color: "var(--color-silver-mist)", fontWeight: 200 }}>{decision.reasoning}</p>
        </li>
      ))}
    </ul>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/DecisionFeed.tsx frontend/src/components/DecisionFeed.test.tsx
git commit -m "feat: add DecisionFeed component"
```

---

### Task 22: PendingApprovals component — the passkey-tap moment

**Files:**
- Create: `frontend/src/components/PendingApprovals.tsx`
- Test: `frontend/src/components/PendingApprovals.test.tsx`

**Interfaces:**
- Consumes: `ApiItem` from Task 19, `api.approveCancel/dismissCancel/preparePayment/confirmPayment` from Task 19.
- Produces: `PendingApprovals({items, onResolved})` in `src/components/PendingApprovals.tsx`. This is the component that opens the Prava hosted checkout (`iframe_url`) for the user's passkey approval, then reports completion back via `confirmPayment`. Consumed by `App.tsx` in Task 26.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/PendingApprovals.test.tsx
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { PendingApprovals } from "./PendingApprovals";
import { api } from "../api";
import type { ApiItem } from "../api";

vi.mock("../api", () => ({
  api: {
    approveCancel: vi.fn(),
    dismissCancel: vi.fn(),
    preparePayment: vi.fn(),
    confirmPayment: vi.fn(),
  },
}));

const cancelItem: ApiItem = {
  id: 1, vendor: "Notion", amount: 8.0, type: "subscription", mode: "personal",
  source: "gmail", due_date: null, status: "cancel_candidate",
};

const paymentItem: ApiItem = {
  id: 2, vendor: "Namecheap (demo)", amount: 12.98, type: "domain", mode: "team",
  source: "fixture", due_date: null, status: "pending_payment",
};

describe("PendingApprovals", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    (window.open as unknown) = vi.fn();
  });

  it("shows the empty state when nothing is pending", () => {
    render(<PendingApprovals items={[]} onResolved={() => {}} />);
    expect(screen.getByText("Nothing pending approval.")).toBeInTheDocument();
  });

  it("calls approveCancel and onResolved when Approve cancel is clicked", async () => {
    const onResolved = vi.fn();
    (api.approveCancel as ReturnType<typeof vi.fn>).mockResolvedValue({ status: "approved_cancel" });
    render(<PendingApprovals items={[cancelItem]} onResolved={onResolved} />);

    fireEvent.click(screen.getByText("Approve cancel"));

    await waitFor(() => expect(api.approveCancel).toHaveBeenCalledWith(1));
    expect(onResolved).toHaveBeenCalled();
  });

  it("prepares payment and opens the Prava iframe URL on 'Approve with passkey'", async () => {
    (api.preparePayment as ReturnType<typeof vi.fn>).mockResolvedValue({
      session_id: "sess_abc", iframe_url: "https://sandbox.collect.prava.space/sess_abc",
    });
    render(<PendingApprovals items={[paymentItem]} onResolved={() => {}} />);

    fireEvent.click(screen.getByText("Approve with passkey"));

    await waitFor(() => expect(api.preparePayment).toHaveBeenCalledWith(2));
    expect(window.open).toHaveBeenCalledWith("https://sandbox.collect.prava.space/sess_abc", "_blank", "noopener,noreferrer");
    expect(await screen.findByText("I've completed the passkey approval")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './PendingApprovals'`

- [ ] **Step 3: Write minimal implementation**

```tsx
// frontend/src/components/PendingApprovals.tsx
import { useState } from "react";
import type { ApiItem } from "../api";
import { api } from "../api";

interface PendingApprovalsProps {
  items: ApiItem[];
  onResolved: () => void;
}

export function PendingApprovals({ items, onResolved }: PendingApprovalsProps) {
  const [pravaSessionByItem, setPravaSessionByItem] = useState<Record<number, string>>({});

  const cancelCandidates = items.filter((item) => item.status === "cancel_candidate");
  const paymentCandidates = items.filter((item) => item.status === "pending_payment" || item.status === "awaiting_passkey");

  async function handleApproveCancel(itemId: number) {
    await api.approveCancel(itemId);
    onResolved();
  }

  async function handleDismissCancel(itemId: number) {
    await api.dismissCancel(itemId);
    onResolved();
  }

  async function handleStartPayment(itemId: number) {
    const { session_id, iframe_url } = await api.preparePayment(itemId);
    setPravaSessionByItem((prev) => ({ ...prev, [itemId]: session_id }));
    window.open(iframe_url, "_blank", "noopener,noreferrer");
  }

  async function handleConfirmPayment(itemId: number) {
    const sessionId = pravaSessionByItem[itemId];
    if (!sessionId) return;
    await api.confirmPayment(itemId, sessionId);
    onResolved();
  }

  if (cancelCandidates.length === 0 && paymentCandidates.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>Nothing pending approval.</p>;
  }

  return (
    <div>
      {cancelCandidates.map((item) => (
        <div key={item.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <p>Cancel {item.vendor} (${item.amount.toFixed(2)})?</p>
          <button className="btn-primary" onClick={() => handleApproveCancel(item.id)}>Approve cancel</button>
          <button onClick={() => handleDismissCancel(item.id)}>Keep it</button>
        </div>
      ))}
      {paymentCandidates.map((item) => (
        <div key={item.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <p>Pay {item.vendor} (${item.amount.toFixed(2)}) via Prava?</p>
          {!pravaSessionByItem[item.id] ? (
            <button className="btn-primary" onClick={() => handleStartPayment(item.id)}>Approve with passkey</button>
          ) : (
            <button className="btn-primary" onClick={() => handleConfirmPayment(item.id)}>I've completed the passkey approval</button>
          )}
        </div>
      ))}
    </div>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/PendingApprovals.tsx frontend/src/components/PendingApprovals.test.tsx
git commit -m "feat: add PendingApprovals component with Prava passkey flow"
```

---

### Task 23: TransactionLog component — the payment-clarity view

**Files:**
- Create: `frontend/src/components/TransactionLog.tsx`
- Test: `frontend/src/components/TransactionLog.test.tsx`

**Interfaces:**
- Consumes: `ApiTransaction` from Task 19.
- Produces: `TransactionLog({transactions})` in `src/components/TransactionLog.tsx`. Consumed by `App.tsx` in Task 26.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/TransactionLog.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TransactionLog } from "./TransactionLog";
import type { ApiTransaction } from "../api";

describe("TransactionLog", () => {
  it("shows an empty state with no transactions", () => {
    render(<TransactionLog transactions={[]} />);
    expect(screen.getByText("No transactions yet.")).toBeInTheDocument();
  });

  it("labels a real sandbox transaction distinctly from a simulated one", () => {
    const txns: ApiTransaction[] = [
      { id: 1, item_id: 1, prava_txn_id: "sess_real", amount: 12.98, status: "real", spend_limit_remaining: 87.02 },
      { id: 2, item_id: 2, prava_txn_id: "sess_sim", amount: 5.0, status: "simulated", spend_limit_remaining: null },
    ];
    render(<TransactionLog transactions={txns} />);
    expect(screen.getByText("Real (sandbox)")).toBeInTheDocument();
    expect(screen.getByText("SIMULATED")).toBeInTheDocument();
    expect(screen.getByText("$87.02")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './TransactionLog'`

- [ ] **Step 3: Write minimal implementation**

```tsx
// frontend/src/components/TransactionLog.tsx
import type { ApiTransaction } from "../api";

interface TransactionLogProps {
  transactions: ApiTransaction[];
}

export function TransactionLog({ transactions }: TransactionLogProps) {
  if (transactions.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>No transactions yet.</p>;
  }

  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr style={{ color: "var(--color-ash-gray)", fontSize: "var(--text-caption)", textTransform: "uppercase" }}>
          <th style={{ textAlign: "left" }}>Prava txn</th>
          <th style={{ textAlign: "left" }}>Amount</th>
          <th style={{ textAlign: "left" }}>Status</th>
          <th style={{ textAlign: "left" }}>Spend limit remaining</th>
        </tr>
      </thead>
      <tbody>
        {transactions.map((txn) => (
          <tr key={txn.id}>
            <td>{txn.prava_txn_id}</td>
            <td>${txn.amount.toFixed(2)}</td>
            <td className={txn.status === "simulated" ? "badge-attention" : ""}>
              {txn.status === "simulated" ? "SIMULATED" : "Real (sandbox)"}
            </td>
            <td>{txn.spend_limit_remaining !== null ? `$${txn.spend_limit_remaining.toFixed(2)}` : "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/TransactionLog.tsx frontend/src/components/TransactionLog.test.tsx
git commit -m "feat: add TransactionLog component distinguishing real vs simulated"
```

---

### Task 24: MemoryPanel component — what the agent has learned

**Files:**
- Create: `frontend/src/components/MemoryPanel.tsx`
- Test: `frontend/src/components/MemoryPanel.test.tsx`

**Interfaces:**
- Consumes: `ApiMemory` from Task 19.
- Produces: `MemoryPanel({memories})` in `src/components/MemoryPanel.tsx`. Consumed by `App.tsx` in Task 26.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/MemoryPanel.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MemoryPanel } from "./MemoryPanel";
import type { ApiMemory } from "../api";

describe("MemoryPanel", () => {
  it("shows an empty state when there are no memories", () => {
    render(<MemoryPanel memories={[]} />);
    expect(screen.getByText("The agent hasn't learned anything yet.")).toBeInTheDocument();
  });

  it("renders the kind label, scope, and content for each memory", () => {
    const memory: ApiMemory = { id: 1, kind: "preference", scope: "vercel", content: "user always keeps Vercel", weight: 1.3 };
    render(<MemoryPanel memories={[memory]} />);
    expect(screen.getByText(/Learned preference · vercel/)).toBeInTheDocument();
    expect(screen.getByText("user always keeps Vercel")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './MemoryPanel'`

- [ ] **Step 3: Write minimal implementation**

```tsx
// frontend/src/components/MemoryPanel.tsx
import type { ApiMemory } from "../api";

interface MemoryPanelProps {
  memories: ApiMemory[];
}

const KIND_LABELS: Record<string, string> = {
  preference: "Learned preference",
  decision_history: "Past decision",
  vendor_pattern: "Vendor pattern",
};

export function MemoryPanel({ memories }: MemoryPanelProps) {
  if (memories.length === 0) {
    return <p style={{ color: "var(--color-ash-gray)" }}>The agent hasn't learned anything yet.</p>;
  }

  return (
    <ul style={{ listStyle: "none", padding: 0 }}>
      {memories.map((memory) => (
        <li key={memory.id} className="card" style={{ marginBottom: "var(--space-12)" }}>
          <span style={{ color: "var(--color-electric-iris)", fontSize: "var(--text-caption)", textTransform: "uppercase" }}>
            {KIND_LABELS[memory.kind] ?? memory.kind} · {memory.scope}
          </span>
          <p style={{ fontWeight: 200 }}>{memory.content}</p>
        </li>
      ))}
    </ul>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/MemoryPanel.tsx frontend/src/components/MemoryPanel.test.tsx
git commit -m "feat: add MemoryPanel component showing learned preferences"
```

---

### Task 25: StatsDashboard component — charts

**Files:**
- Create: `frontend/src/components/StatsDashboard.tsx`
- Test: `frontend/src/components/StatsDashboard.test.tsx`

**Interfaces:**
- Consumes: `ApiStats` from Task 19.
- Produces: `StatsDashboard({stats})` in `src/components/StatsDashboard.tsx`, using recharts with the Electric Iris/Saffron Spark/Deep Verdant/Silver Mist palette. Consumed by `App.tsx` in Task 26.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/components/StatsDashboard.test.tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatsDashboard } from "./StatsDashboard";
import type { ApiStats } from "../api";

const stats: ApiStats = {
  spend_under_management: { personal: 15.99, team: 52.98, total: 68.97 },
  savings: 8.0,
  spend_by_category: { subscription: 15.99, domain: 12.98 },
  top_vendors: [{ vendor: "AWS", amount: 40.0 }],
  upcoming_renewals: [{ vendor: "Netflix", amount: 15.99, due_date: "2026-08-15T00:00:00" }],
};

describe("StatsDashboard", () => {
  it("renders total spend under management and its personal/team split", () => {
    render(<StatsDashboard stats={stats} />);
    expect(screen.getByTestId("spend-total")).toHaveTextContent("$68.97");
    expect(screen.getByText(/Personal \$15\.99/)).toBeInTheDocument();
    expect(screen.getByText(/Team \$52\.98/)).toBeInTheDocument();
  });

  it("renders the savings total", () => {
    render(<StatsDashboard stats={stats} />);
    expect(screen.getByTestId("savings-total")).toHaveTextContent("$8.00");
  });

  it("renders the upcoming renewals list", () => {
    render(<StatsDashboard stats={stats} />);
    expect(screen.getByText(/Netflix — \$15\.99 on/)).toBeInTheDocument();
  });

  it("shows an empty state when there are no upcoming renewals", () => {
    render(<StatsDashboard stats={{ ...stats, upcoming_renewals: [] }} />);
    expect(screen.getByText("Nothing due in the next 30 days.")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — `Cannot find module './StatsDashboard'`

- [ ] **Step 3: Write minimal implementation**

```bash
cd frontend && npm install recharts
```

```tsx
// frontend/src/components/StatsDashboard.tsx
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from "recharts";
import type { ApiStats } from "../api";

interface StatsDashboardProps {
  stats: ApiStats;
}

const CATEGORY_COLORS = ["#8052ff", "#ffb829", "#15846e", "#bdbdbd"];

export function StatsDashboard({ stats }: StatsDashboardProps) {
  const categoryData = Object.entries(stats.spend_by_category).map(([name, value]) => ({ name, value }));

  return (
    <div>
      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Spend under management</h3>
        <p data-testid="spend-total">${stats.spend_under_management.total.toFixed(2)}</p>
        <p style={{ color: "var(--color-ash-gray)" }}>
          Personal ${stats.spend_under_management.personal.toFixed(2)} · Team ${stats.spend_under_management.team.toFixed(2)}
        </p>
      </div>

      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Savings</h3>
        <p data-testid="savings-total" style={{ color: "var(--color-saffron-spark)" }}>${stats.savings.toFixed(2)}</p>
      </div>

      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Spend by category</h3>
        <ResponsiveContainer width="100%" height={220}>
          <PieChart>
            <Pie data={categoryData} dataKey="value" nameKey="name" outerRadius={80}>
              {categoryData.map((entry, index) => (
                <Cell key={entry.name} fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]} />
              ))}
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
      </div>

      <div className="card" style={{ marginBottom: "var(--space-24)" }}>
        <h3>Top vendors by spend</h3>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={stats.top_vendors}>
            <XAxis dataKey="vendor" stroke="var(--color-ash-gray)" />
            <YAxis stroke="var(--color-ash-gray)" />
            <Tooltip />
            <Bar dataKey="amount" fill="#8052ff" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="card">
        <h3>Upcoming renewals</h3>
        {stats.upcoming_renewals.length === 0 ? (
          <p style={{ color: "var(--color-ash-gray)" }}>Nothing due in the next 30 days.</p>
        ) : (
          <ul>
            {stats.upcoming_renewals.map((renewal) => (
              <li key={`${renewal.vendor}-${renewal.due_date}`}>
                {renewal.vendor} — ${renewal.amount.toFixed(2)} on {new Date(renewal.due_date).toLocaleDateString()}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/components/StatsDashboard.tsx frontend/src/components/StatsDashboard.test.tsx
git commit -m "feat: add StatsDashboard component with recharts visualizations"
```

---

### Task 26: Wire App.tsx end-to-end — load, mode switch, Run Now

**Files:**
- Modify: `frontend/src/App.tsx` (replace Task 18's minimal shell)
- Test: `frontend/src/App.test.tsx`

**Interfaces:**
- Consumes: `api` from Task 19, `Nav` from Task 18, `ItemList`/`DecisionFeed`/`PendingApprovals`/`TransactionLog`/`MemoryPanel`/`StatsDashboard` from Tasks 20–25.
- Produces: the wired `App` default export — the full dashboard shell.

- [ ] **Step 1: Write the failing test**

```tsx
// frontend/src/App.test.tsx
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "./App";
import { api } from "./api";

vi.mock("./api", () => ({
  api: {
    listItems: vi.fn(),
    listDecisions: vi.fn(),
    listTransactions: vi.fn(),
    listMemory: vi.fn(),
    getStats: vi.fn(),
    runNow: vi.fn(),
    approveCancel: vi.fn(),
    dismissCancel: vi.fn(),
    preparePayment: vi.fn(),
    confirmPayment: vi.fn(),
  },
}));

const emptyStats = {
  spend_under_management: { personal: 0, team: 0, total: 0 },
  savings: 0,
  spend_by_category: {},
  top_vendors: [],
  upcoming_renewals: [],
};

describe("App", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    (api.listItems as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listDecisions as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listTransactions as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.listMemory as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.getStats as ReturnType<typeof vi.fn>).mockResolvedValue(emptyStats);
    (api.runNow as ReturnType<typeof vi.fn>).mockResolvedValue({ ingested: 0, decisions_made: 0 });
  });

  it("loads items, decisions, transactions, memory, and stats on mount", async () => {
    render(<App />);
    await waitFor(() => expect(api.listItems).toHaveBeenCalledWith("personal"));
    expect(api.listDecisions).toHaveBeenCalled();
    expect(api.listTransactions).toHaveBeenCalled();
    expect(api.listMemory).toHaveBeenCalled();
    expect(api.getStats).toHaveBeenCalled();
  });

  it("re-fetches everything when Run Now is clicked", async () => {
    render(<App />);
    await waitFor(() => expect(api.listItems).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByText("Run Now"));

    await waitFor(() => expect(api.runNow).toHaveBeenCalled());
    await waitFor(() => expect(api.listItems).toHaveBeenCalledTimes(2));
  });

  it("re-fetches items scoped to the new mode when the mode toggle changes", async () => {
    render(<App />);
    await waitFor(() => expect(api.listItems).toHaveBeenCalledWith("personal"));

    fireEvent.click(screen.getByRole("tab", { name: "Team" }));

    await waitFor(() => expect(api.listItems).toHaveBeenCalledWith("team"));
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test`
Expected: FAIL — Task 18's `App.tsx` doesn't call any `api` methods yet

- [ ] **Step 3: Write minimal implementation**

```tsx
// frontend/src/App.tsx
import { useEffect, useState, useCallback } from "react";
import { Nav } from "./components/Nav";
import { ItemList } from "./components/ItemList";
import { DecisionFeed } from "./components/DecisionFeed";
import { PendingApprovals } from "./components/PendingApprovals";
import { TransactionLog } from "./components/TransactionLog";
import { MemoryPanel } from "./components/MemoryPanel";
import { StatsDashboard } from "./components/StatsDashboard";
import { api } from "./api";
import type { ApiItem, ApiDecision, ApiTransaction, ApiMemory, ApiStats } from "./api";
import "./theme.css";

type Mode = "personal" | "team";

export default function App() {
  const [mode, setMode] = useState<Mode>("personal");
  const [items, setItems] = useState<ApiItem[]>([]);
  const [decisions, setDecisions] = useState<ApiDecision[]>([]);
  const [transactions, setTransactions] = useState<ApiTransaction[]>([]);
  const [memories, setMemories] = useState<ApiMemory[]>([]);
  const [stats, setStats] = useState<ApiStats | null>(null);

  const refresh = useCallback(async () => {
    const [itemsData, decisionsData, txData, memData, statsData] = await Promise.all([
      api.listItems(mode),
      api.listDecisions(),
      api.listTransactions(),
      api.listMemory(),
      api.getStats(),
    ]);
    setItems(itemsData);
    setDecisions(decisionsData);
    setTransactions(txData);
    setMemories(memData);
    setStats(statsData);
  }, [mode]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function handleRunNow() {
    await api.runNow();
    await refresh();
  }

  return (
    <div style={{ maxWidth: 960, margin: "0 auto", padding: "var(--space-24)" }}>
      <Nav mode={mode} onModeChange={setMode} />
      <button className="btn-primary" onClick={handleRunNow} style={{ margin: "var(--space-18) 0" }}>Run Now</button>

      <h2>Pending approvals</h2>
      <PendingApprovals items={items} onResolved={refresh} />

      <h2>Items</h2>
      <ItemList items={items} />

      <h2>Decision feed</h2>
      <DecisionFeed decisions={decisions} />

      <h2>Transactions</h2>
      <TransactionLog transactions={transactions} />

      <h2>What the agent has learned</h2>
      <MemoryPanel memories={memories} />

      {stats && (
        <>
          <h2>Stats</h2>
          <StatsDashboard stats={stats} />
        </>
      )}
    </div>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/App.tsx frontend/src/App.test.tsx
git commit -m "feat: wire App.tsx end-to-end with mode switch and Run Now"
```

- [ ] **Step 6: Run the full frontend test suite**

Run: `cd frontend && npm test`
Expected: all tests from Tasks 18–26 PASS

---

### Task 27: Demo seed script + README

**Files:**
- Create: `backend/scripts/__init__.py`
- Create: `backend/scripts/seed_demo_data.py`
- Test: `backend/tests/test_seed_demo_data.py`
- Create: `README.md` (project root)

**Interfaces:**
- Consumes: `upsert_collected_item` from Task 4, `record_usage` from Task 6, `CollectedItem` from Task 3.
- Produces: `seed(session_factory) -> int` and `main()` in `backend/scripts/seed_demo_data.py` — a reproducible demo dataset (personal + team Gmail-style items plus baseline usage history) so the dashboard isn't empty on first run, without depending on a live Gmail OAuth session during the demo itself.

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_seed_demo_data.py
from app.models import Item, Usage
from scripts.seed_demo_data import seed


def test_seed_creates_expected_items_and_usage(session_factory):
    count = seed(session_factory)

    assert count == 4
    verify = session_factory()
    assert verify.query(Item).count() == 4
    assert verify.query(Usage).count() == 1
    verify.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_seed_demo_data.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.seed_demo_data'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/scripts/seed_demo_data.py
from __future__ import annotations
from datetime import datetime, timedelta
from typing import Callable
from sqlalchemy.orm import Session
from app.db import init_db, get_session
from app.collectors.base import CollectedItem
from app.ingest import upsert_collected_item
from app.collectors.usage_meter import record_usage

DEMO_RECEIPTS = [
    CollectedItem(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=4), dedupe_key="netflix:2026-08",
    ),
    CollectedItem(
        vendor="Spotify", amount=9.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=20), dedupe_key="spotify:2026-08",
    ),
    CollectedItem(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=12), dedupe_key="notion:2026-08",
    ),
    CollectedItem(
        vendor="Vercel", amount=20.0, type="subscription", mode="team",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=9), dedupe_key="vercel:2026-08",
    ),
]


def seed(session_factory: Callable[[], Session]) -> int:
    session = session_factory()
    try:
        for receipt in DEMO_RECEIPTS:
            upsert_collected_item(session, receipt)
        record_usage(session, "gemini-2.5-flash", prompt_tokens=650_000, candidates_tokens=180_000)
    finally:
        session.close()
    return len(DEMO_RECEIPTS)


def main() -> None:
    init_db()
    count = seed(get_session)
    print(f"Seeded {count} demo items + baseline usage history.")


if __name__ == "__main__":
    main()
```

`backend/scripts/__init__.py` is empty.

```markdown
# README.md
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

- **Gmail receipt detection**: real, once OAuth is configured against a throwaway account.
- **Gemini API usage tracking**: fully real — DueDash meters its own token usage per
  decision cycle and shows real burn rate against your configured monthly budget.
- **Domain-renewal item**: seeded (`source: "fixture"`), clearly labeled `SEEDED DEMO` in
  the UI — no registrar account is wired up.
- **Prava payments**: real sandbox transactions (`https://sandbox.api.prava.space`, test
  cards, real WebAuthn passkey prompts, no real money moved). Any transaction not backed
  by a real sandbox response is labeled `SIMULATED`, never presented as real.

## Testing

```bash
cd backend && pytest -v
cd frontend && npm test
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_seed_demo_data.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/scripts/__init__.py backend/scripts/seed_demo_data.py backend/tests/test_seed_demo_data.py README.md
git commit -m "feat: add demo seed script and project README"
```

- [ ] **Step 6: Run the complete test suite end to end**

Run: `cd backend && pytest -v && cd ../frontend && npm test`
Expected: every test from Tasks 1–27 PASSes
