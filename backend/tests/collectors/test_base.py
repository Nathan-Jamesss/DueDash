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
