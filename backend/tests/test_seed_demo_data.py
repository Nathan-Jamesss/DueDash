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
