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
