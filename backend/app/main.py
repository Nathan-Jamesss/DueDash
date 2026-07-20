# backend/app/main.py
from __future__ import annotations
import os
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
from app.collectors.mbox_gmail import MboxGmailCollector
from app.scheduler import CycleScheduler

_scheduler: CycleScheduler | None = None
_prava_client = PravaClient(secret_key=settings.prava_secret_key, base_url=settings.prava_base_url)


def _decision_provider_factory(session: Session) -> GeminiDecisionProvider:
    client = RealGeminiClient(api_keys=settings.gemini_key_list())
    return GeminiDecisionProvider(client, session)


def _build_collectors(session: Session) -> list:
    collectors = [
        DomainFixtureCollector(),
        UsageMeterCollector(session, monthly_token_budget=settings.gemini_token_budget_monthly),
    ]
    if settings.gmail_mbox_path and os.path.exists(settings.gmail_mbox_path):
        collectors.append(MboxGmailCollector(settings.gmail_mbox_path))
    return collectors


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
