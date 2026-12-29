"""Offline API and SQL boundary tests, with optional application dependencies."""

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlglot")
pytest.importorskip("sqlalchemy")

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.text_sql import validate_sql
from src.optimization import Scenario, simulate


def test_sql_accepts_whitelisted_aggregate_and_caps_rows():
    safe = validate_sql("SELECT SUM(recorded_sales) AS revenue FROM v_weekly_sales LIMIT 500")
    assert "LIMIT 100" in safe


@pytest.mark.parametrize("query",[
    "UPDATE v_weekly_sales SET baskets = 0",
    "SELECT household_key FROM v_weekly_sales",
    "SELECT household_key FROM fact_transaction",
    "SELECT * FROM promosense.v_weekly_sales",
    "SELECT * FROM v_weekly_sales JOIN v_campaign_summary",
    "SELECT * FROM v_weekly_sales; SELECT * FROM v_campaign_summary",
])
def test_sql_rejects_mutations_nonapproved_fields_and_multiple_statements(query):
    with pytest.raises(ValueError):
        validate_sql(query)


def test_api_overview_and_validation():
    with TestClient(app) as client:
        assert client.get("/health").json()["status"]=="ok"
        overview = client.get("/analytics/overview")
        assert overview.status_code==200
        assert overview.json()["recorded_sales"]==8057463.08
        assert client.post("/simulation/discount",json={}).status_code==422


def test_no_promotion_scenario_preserves_baseline_and_cost_is_explicit():
    inputs=Scenario(100,5,2,-1,20,1000,.2)
    result=simulate(inputs)
    assert result["simulation"]
    assert result["scenarios"][0]["profit"]==300
    assert result["scenarios"][0]["incremental_profit"]==0
    assert result["scenarios"][0]["roi"] is None
    assert all(row["discount"]<=.2 for row in result["scenarios"] if row["within_supported_range"])
