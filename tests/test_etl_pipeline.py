"""Pytest unit and data-quality tests for Marketing Pulse ETL modules."""

from decimal import Decimal
from pathlib import Path
import pandas as pd
import pytest

from marketing_pulse.clean import (
    deduplicate_records,
    normalize_campaigns,
    normalize_crm_leads,
    normalize_web_events,
)
from marketing_pulse.ingest import SchemaValidationError, read_source_csv
from marketing_pulse.transform import (
    build_dim_accounts_rows,
    build_dim_campaigns_rows,
    build_fact_campaign_performance_rows,
    build_fact_leads_rows,
    build_fact_web_events_rows,
)
from marketing_pulse.validate import (
    validate_campaigns,
    validate_crm_leads,
    validate_web_events,
)

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "data" / "sample"


def test_read_source_csv_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(SchemaValidationError, match="not found"):
        read_source_csv(tmp_path / "missing.csv", "campaigns")


def test_read_source_csv_empty_file_raises(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    with pytest.raises(SchemaValidationError, match="empty"):
        read_source_csv(empty_file, "campaigns")


def test_read_source_csv_missing_required_column_raises(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad_campaigns.csv"
    bad_file.write_text("campaign_id,campaign_name\nCMP-1,Test\n", encoding="utf-8")
    with pytest.raises(SchemaValidationError, match="missing required columns"):
        read_source_csv(bad_file, "campaigns")


def test_sample_campaigns_cleaning_validation_and_dedup() -> None:
    raw = read_source_csv(SAMPLE_DIR / "campaigns.csv", "campaigns")
    assert len(raw) == 32

    norm = normalize_campaigns(raw)
    valid, quarantined, err_issues = validate_campaigns(norm)
    clean, warn_issues = deduplicate_records(
        valid,
        source_name="campaigns",
        key_columns=["campaign_id", "metric_date"],
        sort_by=["_source_row"],
    )

    assert len(quarantined) == 5
    assert {q["issue_type"] for q in quarantined} == {
        "negative_value",
        "invalid_type",
        "invalid_metric_logic",
        "invalid_date",
        "missing_required",
    }
    assert len(warn_issues) == 2
    assert all(issue.severity == "WARNING" for issue in warn_issues)
    assert all(issue.severity == "ERROR" for issue in err_issues)

    # 32 read - 5 quarantined - 2 duplicates = 25 clean daily rows across 8 campaigns
    assert len(clean) == 25
    dim_rows = build_dim_campaigns_rows(clean)
    assert len(dim_rows) == 8

    # Verify canonicalization & zero-spend organic retention
    cmp107 = clean[clean["campaign_id"] == "CMP-107"].iloc[0]
    assert cmp107["channel"] == "LinkedIn Ads"
    assert cmp107["status"] == "completed"
    assert cmp107["region"] == "EMEA"

    cmp106 = clean[clean["campaign_id"] == "CMP-106"].iloc[0]
    assert cmp106["spend"] == Decimal("0.00")


def test_sample_web_events_and_crm_leads_pipeline_counts() -> None:
    raw_camp = read_source_csv(SAMPLE_DIR / "campaigns.csv", "campaigns")
    valid_camp, _, _ = validate_campaigns(normalize_campaigns(raw_camp))
    clean_camp, _ = deduplicate_records(
        valid_camp,
        source_name="campaigns",
        key_columns=["campaign_id", "metric_date"],
        sort_by=["_source_row"],
    )
    valid_campaign_ids = set(clean_camp["campaign_id"].tolist())

    # Web events
    raw_web = read_source_csv(SAMPLE_DIR / "web_events.csv", "web_events")
    assert len(raw_web) == 25
    valid_web, q_web, _ = validate_web_events(normalize_web_events(raw_web), valid_campaign_ids)
    clean_web, dedupe_web = deduplicate_records(
        valid_web,
        source_name="web_events",
        key_columns=["event_id"],
        sort_by=["_source_row"],
    )
    assert len(q_web) == 3
    assert {q["issue_type"] for q in q_web} == {"missing_required", "orphan_fk", "invalid_date"}
    assert len(dedupe_web) == 1
    assert len(clean_web) == 21
    assert clean_web[clean_web["event_id"] == "EVT-1012"].iloc[0]["event_type"] == "pricing_view"
    assert pd.isna(clean_web[clean_web["event_id"] == "EVT-1004"].iloc[0]["campaign_id"])

    # CRM leads
    raw_leads = read_source_csv(SAMPLE_DIR / "crm_leads.csv", "crm_leads")
    assert len(raw_leads) == 20
    valid_leads, q_leads, _ = validate_crm_leads(normalize_crm_leads(raw_leads), valid_campaign_ids)
    clean_leads, dedupe_leads = deduplicate_records(
        valid_leads,
        source_name="crm_leads",
        key_columns=["lead_id"],
        sort_by=["updated_at", "_source_row"],
    )
    assert len(q_leads) == 4
    assert {q["issue_type"] for q in q_leads} == {
        "missing_required",
        "negative_value",
        "orphan_fk",
        "invalid_date_order",
    }
    assert len(dedupe_leads) == 1
    assert len(clean_leads) == 15

    # LD-5004 must keep latest updated_at row ('Opportunity')
    ld5004 = clean_leads[clean_leads["lead_id"] == "LD-5004"].iloc[0]
    assert ld5004["lead_stage"] == "Opportunity"
    # LD-5015 unattributed converted lead retains null campaign_id
    ld5015 = clean_leads[clean_leads["lead_id"] == "LD-5015"].iloc[0]
    assert pd.isna(ld5015["campaign_id"])
    assert bool(ld5015["is_converted"]) is True

    # Dimension & Fact builders convert NaN/NaT to Python None for SQL NULL binding
    dim_accounts = build_dim_accounts_rows(clean_web, clean_leads)
    assert len(dim_accounts) == 10
    assert len(build_fact_campaign_performance_rows(clean_camp, "RUN-TEST")) == 25

    web_tuples = build_fact_web_events_rows(clean_web, "RUN-TEST")
    assert len(web_tuples) == 21
    evt1004_tuple = next(t for t in web_tuples if t[0] == "EVT-1004")
    assert evt1004_tuple[2] is None

    lead_tuples = build_fact_leads_rows(clean_leads, "RUN-TEST")
    assert len(lead_tuples) == 15
    ld5015_tuple = next(t for t in lead_tuples if t[0] == "LD-5015")
    assert ld5015_tuple[2] is None
    ld5004_tuple = next(t for t in lead_tuples if t[0] == "LD-5004")
    assert ld5004_tuple[8] is None  # converted_date is None
