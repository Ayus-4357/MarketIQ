"""Transform clean validated dataframes into MySQL dimension and fact row tuples."""

from typing import Any
import pandas as pd


def _none_if_na(value: Any) -> Any:
    """Convert pandas NaN/NaT values into Python None for MySQL NULL binding."""
    if pd.isna(value):
        return None
    if hasattr(value, "to_pydatetime"):
        return value.to_pydatetime()
    return value


def build_dim_campaigns_rows(campaigns_df: pd.DataFrame) -> list[tuple[Any, ...]]:
    """Extract unique campaign dimension rows from validated campaign performance data."""
    if campaigns_df.empty:
        return []
    dims = (
        campaigns_df.sort_values(by=["campaign_id", "metric_date"])
        .drop_duplicates(subset=["campaign_id"], keep="last")
    )
    return [
        (
            row["campaign_id"],
            row["campaign_name"],
            row["channel"],
            row["objective"],
            row["status"],
            row["region"],
            _none_if_na(row["start_date"]),
            _none_if_na(row["end_date"]),
            row["budget"],
        )
        for _, row in dims.iterrows()
    ]


def build_dim_accounts_rows(
    web_events_df: pd.DataFrame,
    leads_df: pd.DataFrame,
) -> list[tuple[Any, ...]]:
    """Combine and deduplicate B2B account attributes from web events and CRM leads."""
    cols = ["account_id", "account_name", "industry", "company_size", "region"]
    frames = [df[cols] for df in (web_events_df, leads_df) if not df.empty]
    if not frames:
        return []
    combined = pd.concat(frames, ignore_index=True).drop_duplicates(
        subset=["account_id"], keep="last"
    )
    return [
        (
            row["account_id"],
            row["account_name"],
            row["industry"],
            row["company_size"],
            row["region"],
        )
        for _, row in combined.iterrows()
    ]


def build_fact_campaign_performance_rows(
    campaigns_df: pd.DataFrame,
    run_id: str,
) -> list[tuple[Any, ...]]:
    """Map validated campaign daily rows to fact_campaign_performance tuples."""
    if campaigns_df.empty:
        return []
    return [
        (
            row["campaign_id"],
            row["metric_date"],
            int(row["impressions"]),
            int(row["clicks"]),
            row["spend"],
            run_id,
        )
        for _, row in campaigns_df.iterrows()
    ]


def build_fact_web_events_rows(
    web_events_df: pd.DataFrame,
    run_id: str,
) -> list[tuple[Any, ...]]:
    """Map validated web event rows to fact_web_events tuples."""
    if web_events_df.empty:
        return []
    return [
        (
            row["event_id"],
            row["account_id"],
            _none_if_na(row["campaign_id"]),
            row["session_id"],
            row["event_type"],
            row["page_url"],
            _none_if_na(row["event_timestamp"]),
            run_id,
        )
        for _, row in web_events_df.iterrows()
    ]


def build_fact_leads_rows(
    leads_df: pd.DataFrame,
    run_id: str,
) -> list[tuple[Any, ...]]:
    """Map validated CRM lead rows to fact_leads tuples."""
    if leads_df.empty:
        return []
    return [
        (
            row["lead_id"],
            row["account_id"],
            _none_if_na(row["campaign_id"]),
            row["lead_stage"],
            row["lead_status"],
            bool(row["is_converted"]),
            row["revenue_amount"],
            _none_if_na(row["created_date"]),
            _none_if_na(row["converted_date"]),
            _none_if_na(row["updated_at"]),
            run_id,
        )
        for _, row in leads_df.iterrows()
    ]
