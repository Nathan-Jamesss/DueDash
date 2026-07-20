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
