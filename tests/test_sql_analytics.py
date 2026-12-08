"""Integration tests verifying Phase 3 MySQL analytical views against loaded data."""

from decimal import Decimal

from marketing_pulse.config import load_db_config
from marketing_pulse.db import fetch_all_dicts, get_connection


def test_campaign_metrics_no_fanout_and_zero_spend_null_roi() -> None:
    with get_connection(load_db_config()) as conn:
        rows = fetch_all_dicts(conn, "SELECT * FROM vw_campaign_metrics ORDER BY campaign_id")
        raw_spend = fetch_all_dicts(
            conn, "SELECT COALESCE(SUM(spend), 0) AS total FROM fact_campaign_performance"
        )[0]["total"]
        raw_attr_rev = fetch_all_dicts(
            conn,
            "SELECT COALESCE(SUM(revenue_amount), 0) AS total FROM fact_leads "
            "WHERE is_converted = 1 AND campaign_id IS NOT NULL",
        )[0]["total"]

    assert len(rows) == 8
    assert sum(r["total_spend"] for r in rows) == raw_spend == Decimal("119500.00")
    assert sum(r["attributed_revenue"] for r in rows) == raw_attr_rev == Decimal("183400.00")

    by_id = {r["campaign_id"]: r for r in rows}
    # Zero-spend organic campaign must return NULL ROI (never divide-by-zero)
    assert by_id["CMP-106"]["total_spend"] == Decimal("0.00")
    assert by_id["CMP-106"]["roi_pct"] is None
    assert by_id["CMP-103"]["roi_pct"] == Decimal("272.97")


def test_channel_summary_computes_roi_from_channel_totals() -> None:
    with get_connection(load_db_config()) as conn:
        rows = fetch_all_dicts(conn, "SELECT * FROM vw_channel_summary ORDER BY channel")

    by_channel = {r["channel"]: r for r in rows}
    assert len(by_channel) == 6

    # LinkedIn Ads has CMP-101 (+34.62%) and CMP-107 (-100.00%).
    # Channel ROI must be (42000 - 46400) / 46400 = -9.48%, NOT naive average (-32.69%).
    linkedin = by_channel["LinkedIn Ads"]
    assert linkedin["total_spend"] == Decimal("46400.00")
    assert linkedin["attributed_revenue"] == Decimal("42000.00")
    assert linkedin["roi_pct"] == Decimal("-9.48")

    # Google Search: (53000 - 34400) / 34400 = +54.07%
    search = by_channel["Google Search"]
    assert search["total_spend"] == Decimal("34400.00")
    assert search["attributed_revenue"] == Decimal("53000.00")
    assert search["roi_pct"] == Decimal("54.07")

    # Zero-spend channel returns NULL ROI
    assert by_channel["Organic Content"]["total_spend"] == Decimal("0.00")
    assert by_channel["Organic Content"]["roi_pct"] is None


def test_account_pulse_uses_documented_deterministic_formula() -> None:
    with get_connection(load_db_config()) as conn:
        rows = fetch_all_dicts(conn, "SELECT * FROM vw_account_pulse ORDER BY account_id")

    assert len(rows) == 10
    for row in rows:
        expected_web = (int(row["high_intent_events"]) * 15) + (int(row["standard_events"]) * 4)
        expected_camp = int(row["campaign_touches"]) * 6
        expected_total = expected_web + expected_camp + int(row["lead_score"])
        assert int(row["web_score"]) == expected_web
        assert int(row["campaign_score"]) == expected_camp
        assert int(row["pulse_score"]) == expected_total
        if expected_total >= 75:
            assert row["engagement_tier"] == "High"
        elif expected_total >= 40:
            assert row["engagement_tier"] == "Medium"
        else:
            assert row["engagement_tier"] == "Low"

    by_acc = {r["account_id"]: r for r in rows}
    assert int(by_acc["ACC-201"]["pulse_score"]) == 95
    assert by_acc["ACC-201"]["engagement_tier"] == "High"


def test_lead_analytics_and_attribution_split_reconciliation() -> None:
    with get_connection(load_db_config()) as conn:
        leads = fetch_all_dicts(conn, "SELECT * FROM vw_lead_analytics")
        split = fetch_all_dicts(conn, "SELECT * FROM vw_lead_attribution_split")
        raw_total_rev = fetch_all_dicts(
            conn,
            "SELECT COALESCE(SUM(revenue_amount), 0) AS total FROM fact_leads WHERE is_converted = 1",
        )[0]["total"]

    assert len(leads) == 15
    by_type = {r["attribution_type"]: r for r in split}
    assert by_type["Campaign-Attributed"]["total_leads"] == 14
    assert by_type["Campaign-Attributed"]["total_revenue"] == Decimal("183400.00")
    assert by_type["Unattributed"]["total_leads"] == 1
    assert by_type["Unattributed"]["total_revenue"] == Decimal("16500.00")
    assert (
        by_type["Campaign-Attributed"]["total_revenue"] + by_type["Unattributed"]["total_revenue"]
        == raw_total_rev
        == Decimal("199900.00")
    )


def test_funnel_stages_excludes_disqualified_and_reports_separately() -> None:
    with get_connection(load_db_config()) as conn:
        stages = fetch_all_dicts(conn, "SELECT * FROM vw_funnel_stages ORDER BY stage_order")
        raw_disq = fetch_all_dicts(
            conn, "SELECT COUNT(*) AS cnt FROM fact_leads WHERE lead_status = 'Disqualified'"
        )[0]["cnt"]
        raw_active = fetch_all_dicts(
            conn, "SELECT COUNT(*) AS cnt FROM fact_leads WHERE lead_status <> 'Disqualified'"
        )[0]["cnt"]

    assert len(stages) == 5
    assert [s["stage_name"] for s in stages] == ["Lead", "MQL", "SQL", "Opportunity", "Closed-Won"]
    assert [int(s["cumulative_count"]) for s in stages] == [14, 13, 11, 9, 7]
    assert int(stages[0]["cumulative_count"]) == raw_active == 14
    assert int(stages[0]["disqualified_leads_total"]) == raw_disq == 1
    assert int(stages[0]["disqualified_at_stage"]) == 1
    assert [int(s["drop_off_count"]) for s in stages] == [0, 1, 2, 2, 2]


def test_dq_summary_reconciles_with_audit_tables() -> None:
    with get_connection(load_db_config()) as conn:
        dq_rows = fetch_all_dicts(conn, "SELECT * FROM vw_dq_summary")
        total_issues = fetch_all_dicts(conn, "SELECT COUNT(*) AS cnt FROM data_quality_issues")[0]["cnt"]
        runs_count = fetch_all_dicts(conn, "SELECT COUNT(*) AS cnt FROM etl_runs")[0]["cnt"]

    assert runs_count >= 2
    assert sum(int(r["issue_count"]) for r in dq_rows) == total_issues
    for row in dq_rows:
        assert row["quarantine_rate_pct"] == Decimal("15.58")
        assert row["duplicate_rate_pct"] == Decimal("5.19")
