"""Row-level data quality validation and quarantine separation."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
import pandas as pd

from marketing_pulse.models import DataQualityIssue, build_dq_issue

VALID_CAMPAIGN_STATUSES = {"active", "paused", "completed"}
VALID_LEAD_STAGES = {"Lead", "MQL", "SQL", "Opportunity", "Closed-Won"}
VALID_LEAD_STATUSES = {"New", "Nurturing", "Qualified", "Open", "Converted", "Disqualified"}
TRUE_STRINGS = {"true", "1", "yes"}
FALSE_STRINGS = {"false", "0", "no"}


def _parse_int(value: str) -> int | None:
    if value == "":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _parse_decimal(value: str) -> Decimal | None:
    if value == "":
        return None
    try:
        dec = Decimal(value)
        return dec if dec.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _parse_date(value: str) -> date | None:
    if value == "":
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_datetime(value: str) -> datetime | None:
    if value == "":
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _quarantine(
    quarantined: list[dict[str, Any]],
    issues: list[DataQualityIssue],
    *,
    source_name: str,
    record_id: str,
    issue_type: str,
    field_name: str,
    detail: str,
    row_dict: dict[str, Any],
) -> None:
    issues.append(
        build_dq_issue(
            source_name=source_name,
            record_identifier=record_id,
            issue_type=issue_type,
            severity="ERROR",
            field_name=field_name,
            issue_detail=detail,
            row_dict=row_dict,
        )
    )
    quarantined.append(
        {
            "source_name": source_name,
            "source_row": row_dict.get("_source_row"),
            "record_identifier": record_id,
            "issue_type": issue_type,
            "field_name": field_name,
            "issue_detail": detail,
            "raw_payload": {k: v for k, v in row_dict.items() if k != "_source_row"},
        }
    )


def validate_campaigns(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, list[dict[str, Any]], list[DataQualityIssue]]:
    """Validate normalized campaign rows against required fields, types, and business rules."""
    valid_rows: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []
    issues: list[DataQualityIssue] = []

    required = ("campaign_id", "campaign_name", "channel", "objective", "status", "region", "start_date", "metric_date")

    for _, row in df.iterrows():
        raw = row.to_dict()
        rec_id = f"{raw.get('campaign_id') or 'MISSING'} / {raw.get('metric_date') or 'MISSING'}"

        missing_col = next((col for col in required if not raw.get(col)), None)
        if missing_col:
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="missing_required", field_name=missing_col,
                detail=f"Missing required field '{missing_col}'.", row_dict=raw,
            )
            continue

        if raw["status"] not in VALID_CAMPAIGN_STATUSES:
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="invalid_enum", field_name="status",
                detail=f"Invalid campaign status '{raw['status']}'.", row_dict=raw,
            )
            continue

        start_dt = _parse_date(raw["start_date"])
        end_dt = _parse_date(raw["end_date"]) if raw.get("end_date") else None
        metric_dt = _parse_date(raw["metric_date"])
        if start_dt is None or (raw.get("end_date") and end_dt is None) or metric_dt is None:
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="invalid_date", field_name="metric_date",
                detail="Unparseable date in start_date, end_date, or metric_date.", row_dict=raw,
            )
            continue

        if end_dt is not None and end_dt < start_dt:
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="invalid_date_order", field_name="end_date",
                detail=f"end_date ({end_dt}) precedes start_date ({start_dt}).", row_dict=raw,
            )
            continue

        budget = _parse_decimal(raw["budget"])
        impressions = _parse_int(raw["impressions"])
        clicks = _parse_int(raw["clicks"])
        spend = _parse_decimal(raw["spend"])
        if budget is None or impressions is None or clicks is None or spend is None:
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="invalid_type", field_name="impressions/clicks/spend",
                detail="Non-numeric value in budget, impressions, clicks, or spend.", row_dict=raw,
            )
            continue

        if budget < 0 or impressions < 0 or clicks < 0 or spend < 0:
            neg_field = "spend" if spend < 0 else ("budget" if budget < 0 else "impressions/clicks")
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="negative_value", field_name=neg_field,
                detail=f"Negative numeric value not allowed in '{neg_field}'.", row_dict=raw,
            )
            continue

        if clicks > impressions:
            _quarantine(
                quarantined, issues, source_name="campaigns", record_id=rec_id,
                issue_type="invalid_metric_logic", field_name="clicks",
                detail=f"clicks ({clicks}) cannot exceed impressions ({impressions}).", row_dict=raw,
            )
            continue

        valid_rows.append(
            {
                **raw,
                "start_date": start_dt,
                "end_date": end_dt,
                "budget": budget,
                "metric_date": metric_dt,
                "impressions": impressions,
                "clicks": clicks,
                "spend": spend,
            }
        )

    return pd.DataFrame(valid_rows), quarantined, issues


def validate_web_events(
    df: pd.DataFrame,
    valid_campaign_ids: set[str],
) -> tuple[pd.DataFrame, list[dict[str, Any]], list[DataQualityIssue]]:
    """Validate normalized web activity rows including optional campaign FK integrity."""
    valid_rows: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []
    issues: list[DataQualityIssue] = []

    required = ("event_id", "account_id", "account_name", "industry", "company_size", "region", "session_id", "event_type", "page_url", "event_timestamp")

    for _, row in df.iterrows():
        raw = row.to_dict()
        rec_id = raw.get("event_id") or f"ROW-{raw.get('_source_row')}"

        missing_col = next((col for col in required if not raw.get(col)), None)
        if missing_col:
            _quarantine(
                quarantined, issues, source_name="web_events", record_id=rec_id,
                issue_type="missing_required", field_name=missing_col,
                detail=f"Missing required field '{missing_col}'.", row_dict=raw,
            )
            continue

        campaign_id = raw.get("campaign_id") or None
        if campaign_id is not None and campaign_id not in valid_campaign_ids:
            _quarantine(
                quarantined, issues, source_name="web_events", record_id=rec_id,
                issue_type="orphan_fk", field_name="campaign_id",
                detail=f"Referenced campaign_id '{campaign_id}' not found in valid campaigns.", row_dict=raw,
            )
            continue

        event_ts = _parse_datetime(raw["event_timestamp"])
        if event_ts is None:
            _quarantine(
                quarantined, issues, source_name="web_events", record_id=rec_id,
                issue_type="invalid_date", field_name="event_timestamp",
                detail=f"Unparseable event_timestamp '{raw['event_timestamp']}'.", row_dict=raw,
            )
            continue

        valid_rows.append(
            {
                **raw,
                "campaign_id": campaign_id,
                "event_timestamp": event_ts,
            }
        )

    return pd.DataFrame(valid_rows), quarantined, issues


def validate_crm_leads(
    df: pd.DataFrame,
    valid_campaign_ids: set[str],
) -> tuple[pd.DataFrame, list[dict[str, Any]], list[DataQualityIssue]]:
    """Validate normalized CRM lead rows including FK, date order, and non-negative revenue."""
    valid_rows: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []
    issues: list[DataQualityIssue] = []

    required = ("lead_id", "account_id", "account_name", "industry", "company_size", "region", "lead_stage", "lead_status", "is_converted", "revenue_amount", "created_date", "updated_at")

    for _, row in df.iterrows():
        raw = row.to_dict()
        rec_id = raw.get("lead_id") or f"ROW-{raw.get('_source_row')}"

        missing_col = next((col for col in required if not raw.get(col)), None)
        if missing_col:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="missing_required", field_name=missing_col,
                detail=f"Missing required field '{missing_col}'.", row_dict=raw,
            )
            continue

        if raw["lead_stage"] not in VALID_LEAD_STAGES:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="invalid_enum", field_name="lead_stage",
                detail=f"Invalid lead_stage '{raw['lead_stage']}'.", row_dict=raw,
            )
            continue

        if raw["lead_status"] not in VALID_LEAD_STATUSES:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="invalid_enum", field_name="lead_status",
                detail=f"Invalid lead_status '{raw['lead_status']}'.", row_dict=raw,
            )
            continue

        conv_str = raw["is_converted"]
        if conv_str in TRUE_STRINGS:
            is_converted = True
        elif conv_str in FALSE_STRINGS:
            is_converted = False
        else:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="invalid_type", field_name="is_converted",
                detail=f"Invalid boolean value '{conv_str}' for is_converted.", row_dict=raw,
            )
            continue

        campaign_id = raw.get("campaign_id") or None
        if campaign_id is not None and campaign_id not in valid_campaign_ids:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="orphan_fk", field_name="campaign_id",
                detail=f"Referenced campaign_id '{campaign_id}' not found in valid campaigns.", row_dict=raw,
            )
            continue

        revenue = _parse_decimal(raw["revenue_amount"])
        if revenue is None:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="invalid_type", field_name="revenue_amount",
                detail=f"Non-numeric revenue_amount '{raw['revenue_amount']}'.", row_dict=raw,
            )
            continue
        if revenue < 0:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="negative_value", field_name="revenue_amount",
                detail=f"Negative revenue_amount ({revenue}) is not allowed.", row_dict=raw,
            )
            continue

        created_dt = _parse_date(raw["created_date"])
        converted_dt = _parse_date(raw["converted_date"]) if raw.get("converted_date") else None
        updated_ts = _parse_datetime(raw["updated_at"])
        if created_dt is None or (raw.get("converted_date") and converted_dt is None) or updated_ts is None:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="invalid_date", field_name="created_date/converted_date/updated_at",
                detail="Unparseable date or timestamp on lead record.", row_dict=raw,
            )
            continue

        if converted_dt is not None and converted_dt < created_dt:
            _quarantine(
                quarantined, issues, source_name="crm_leads", record_id=rec_id,
                issue_type="invalid_date_order", field_name="converted_date",
                detail=f"converted_date ({converted_dt}) precedes created_date ({created_dt}).",
                row_dict=raw,
            )
            continue

        valid_rows.append(
            {
                **raw,
                "campaign_id": campaign_id,
                "is_converted": is_converted,
                "revenue_amount": revenue,
                "created_date": created_dt,
                "converted_date": converted_dt,
                "updated_at": updated_ts,
            }
        )

    return pd.DataFrame(valid_rows), quarantined, issues
