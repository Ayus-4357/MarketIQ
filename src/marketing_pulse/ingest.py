"""Multi-source CSV ingestion and header schema validation."""

from pathlib import Path
import pandas as pd


class SchemaValidationError(ValueError):
    """Raised when a source file is missing, empty, or lacks required columns."""


REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "campaigns": (
        "campaign_id",
        "campaign_name",
        "channel",
        "objective",
        "status",
        "region",
        "start_date",
        "end_date",
        "budget",
        "metric_date",
        "impressions",
        "clicks",
        "spend",
    ),
    "web_events": (
        "event_id",
        "account_id",
        "account_name",
        "industry",
        "company_size",
        "region",
        "campaign_id",
        "session_id",
        "event_type",
        "page_url",
        "event_timestamp",
    ),
    "crm_leads": (
        "lead_id",
        "account_id",
        "account_name",
        "industry",
        "company_size",
        "region",
        "campaign_id",
        "lead_stage",
        "lead_status",
        "is_converted",
        "revenue_amount",
        "created_date",
        "converted_date",
        "updated_at",
    ),
}


def read_source_csv(file_path: Path, source_name: str) -> pd.DataFrame:
    """Read a source CSV as raw strings, validate required columns, and track row numbers."""
    if source_name not in REQUIRED_COLUMNS:
        raise ValueError(f"Unsupported source_name: {source_name!r}")
    if not file_path.exists():
        raise SchemaValidationError(f"Source file not found: {file_path}")

    try:
        df = pd.read_csv(file_path, dtype=str, keep_default_na=False)
    except pd.errors.EmptyDataError as exc:
        raise SchemaValidationError(f"Source file {file_path.name} is empty") from exc

    expected = REQUIRED_COLUMNS[source_name]
    missing = [col for col in expected if col not in df.columns]
    if missing:
        raise SchemaValidationError(
            f"Source {source_name} missing required columns: {', '.join(missing)}"
        )

    if df.empty:
        raise SchemaValidationError(f"Source {source_name} contains 0 data rows")

    df = df.copy()
    df["_source_row"] = [idx + 2 for idx in range(len(df))]  # 1-based CSV line incl. header
    return df
