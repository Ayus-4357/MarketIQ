"""Data standardization and deterministic duplicate handling."""

import pandas as pd

from marketing_pulse.models import DataQualityIssue, build_dq_issue

CHANNEL_MAP = {
    "linkedin ads": "LinkedIn Ads",
    "google search": "Google Search",
    "events & webinars": "Events & Webinars",
    "email nurture": "Email Nurture",
    "display ads": "Display Ads",
    "organic content": "Organic Content",
}

REGION_MAP = {
    "north america": "North America",
    "emea": "EMEA",
    "apac": "APAC",
}

STAGE_MAP = {
    "lead": "Lead",
    "mql": "MQL",
    "sql": "SQL",
    "opportunity": "Opportunity",
    "closed-won": "Closed-Won",
}

LEAD_STATUS_MAP = {
    "new": "New",
    "nurturing": "Nurturing",
    "qualified": "Qualified",
    "open": "Open",
    "converted": "Converted",
    "disqualified": "Disqualified",
}


def _strip_all_strings(df: pd.DataFrame) -> pd.DataFrame:
    """Trim leading and trailing whitespace from all string columns."""
    cleaned = df.copy()
    for col in cleaned.columns:
        if col != "_source_row":
            cleaned[col] = cleaned[col].astype(str).str.strip()
    return cleaned


def _canonicalize(value: str, mapping: dict[str, str]) -> str:
    """Map case-insensitive values to canonical labels when known."""
    if not value:
        return ""
    return mapping.get(value.lower(), value)


def normalize_campaigns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize whitespace and categorical casing on raw campaign rows."""
    cleaned = _strip_all_strings(df)
    cleaned["campaign_id"] = cleaned["campaign_id"].str.upper()
    cleaned["channel"] = cleaned["channel"].apply(lambda v: _canonicalize(v, CHANNEL_MAP))
    cleaned["region"] = cleaned["region"].apply(lambda v: _canonicalize(v, REGION_MAP))
    cleaned["status"] = cleaned["status"].str.lower()
    return cleaned


def normalize_web_events(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize whitespace, IDs, and event_type casing on raw web event rows."""
    cleaned = _strip_all_strings(df)
    cleaned["event_id"] = cleaned["event_id"].str.upper()
    cleaned["account_id"] = cleaned["account_id"].str.upper()
    cleaned["campaign_id"] = cleaned["campaign_id"].str.upper()
    cleaned["region"] = cleaned["region"].apply(lambda v: _canonicalize(v, REGION_MAP))
    cleaned["event_type"] = cleaned["event_type"].str.lower()
    return cleaned


def normalize_crm_leads(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize whitespace, IDs, stage, status, and boolean strings on CRM leads."""
    cleaned = _strip_all_strings(df)
    cleaned["lead_id"] = cleaned["lead_id"].str.upper()
    cleaned["account_id"] = cleaned["account_id"].str.upper()
    cleaned["campaign_id"] = cleaned["campaign_id"].str.upper()
    cleaned["region"] = cleaned["region"].apply(lambda v: _canonicalize(v, REGION_MAP))
    cleaned["lead_stage"] = cleaned["lead_stage"].apply(lambda v: _canonicalize(v, STAGE_MAP))
    cleaned["lead_status"] = cleaned["lead_status"].apply(
        lambda v: _canonicalize(v, LEAD_STATUS_MAP)
    )
    cleaned["is_converted"] = cleaned["is_converted"].str.lower()
    return cleaned


def deduplicate_records(
    df: pd.DataFrame,
    *,
    source_name: str,
    key_columns: list[str],
    sort_by: list[str] | None = None,
) -> tuple[pd.DataFrame, list[DataQualityIssue]]:
    """Remove duplicate business-key rows (keeping latest) and emit WARNING audit records."""
    if df.empty:
        return df.copy(), []

    working = df.copy()
    if sort_by:
        working = working.sort_values(by=sort_by, ascending=True, kind="mergesort")

    dup_mask = working.duplicated(subset=key_columns, keep="last")
    dropped = working[dup_mask]
    deduped = working[~dup_mask].reset_index(drop=True)

    issues: list[DataQualityIssue] = []
    field_label = ",".join(key_columns)
    for _, row in dropped.iterrows():
        row_dict = row.to_dict()
        rec_id = " / ".join(str(row_dict.get(col, "")) for col in key_columns)
        issues.append(
            build_dq_issue(
                source_name=source_name,
                record_identifier=rec_id,
                issue_type="duplicate_record",
                severity="WARNING",
                field_name=field_label,
                issue_detail=(
                    f"Duplicate record on ({field_label}) at source row "
                    f"{row_dict.get('_source_row')}; retained latest occurrence."
                ),
                row_dict=row_dict,
            )
        )

    return deduped, issues
