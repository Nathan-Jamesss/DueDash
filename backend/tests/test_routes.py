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
