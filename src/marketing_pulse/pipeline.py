"""End-to-end Marketing Pulse ETL pipeline orchestrator."""

from dataclasses import dataclass
from datetime import datetime
import json
import logging
from pathlib import Path
from uuid import uuid4
import pandas as pd

from marketing_pulse.clean import (
    deduplicate_records,
    normalize_campaigns,
    normalize_crm_leads,
    normalize_web_events,
)
from marketing_pulse.config import DbConfig, PathConfig, get_path_config, load_db_config
from marketing_pulse.db import execute_many_upsert, get_connection
from marketing_pulse.ingest import read_source_csv
from marketing_pulse.models import DataQualityIssue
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

logger = logging.getLogger(__name__)

UPSERT_DIM_CAMPAIGNS_SQL = """
INSERT INTO dim_campaigns (
    campaign_id, campaign_name, channel, objective, status, region, start_date, end_date, budget
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    campaign_name = VALUES(campaign_name),
    channel = VALUES(channel),
    objective = VALUES(objective),
    status = VALUES(status),
    region = VALUES(region),
    start_date = VALUES(start_date),
    end_date = VALUES(end_date),
    budget = VALUES(budget)
"""

UPSERT_DIM_ACCOUNTS_SQL = """
INSERT INTO dim_accounts (
    account_id, account_name, industry, company_size, region
) VALUES (%s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    account_name = VALUES(account_name),
    industry = VALUES(industry),
    company_size = VALUES(company_size),
    region = VALUES(region)
"""

UPSERT_FACT_PERF_SQL = """
INSERT INTO fact_campaign_performance (
    campaign_id, metric_date, impressions, clicks, spend, etl_run_id
) VALUES (%s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    impressions = VALUES(impressions),
    clicks = VALUES(clicks),
    spend = VALUES(spend),
    etl_run_id = VALUES(etl_run_id)
"""

UPSERT_FACT_WEB_EVENTS_SQL = """
INSERT INTO fact_web_events (
    event_id, account_id, campaign_id, session_id, event_type, page_url, event_timestamp, etl_run_id
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    account_id = VALUES(account_id),
    campaign_id = VALUES(campaign_id),
    session_id = VALUES(session_id),
    event_type = VALUES(event_type),
    page_url = VALUES(page_url),
    event_timestamp = VALUES(event_timestamp),
    etl_run_id = VALUES(etl_run_id)
"""

UPSERT_FACT_LEADS_SQL = """
INSERT INTO fact_leads (
    lead_id, account_id, campaign_id, lead_stage, lead_status, is_converted,
    revenue_amount, created_date, converted_date, updated_at, etl_run_id
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    account_id = VALUES(account_id),
    campaign_id = VALUES(campaign_id),
    lead_stage = VALUES(lead_stage),
    lead_status = VALUES(lead_status),
    is_converted = VALUES(is_converted),
    revenue_amount = VALUES(revenue_amount),
    created_date = VALUES(created_date),
    converted_date = VALUES(converted_date),
    updated_at = VALUES(updated_at),
    etl_run_id = VALUES(etl_run_id)
"""

INSERT_DQ_ISSUE_SQL = """
INSERT INTO data_quality_issues (
    run_id, source_name, record_identifier, issue_type, severity,
    field_name, issue_detail, raw_payload_snippet
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


@dataclass(frozen=True)
class RunSummary:
    """Structured summary returned after executing the ETL pipeline."""

    run_id: str
    status: str
    rows_read: int
    rows_valid: int
    duplicates_removed: int
    rows_quarantined: int
    rows_loaded: int
    dim_campaigns_count: int
    dim_accounts_count: int
    fact_performance_count: int
    fact_web_events_count: int
    fact_leads_count: int
    dq_issues_count: int
    quarantine_file: Path | None


def _generate_run_id() -> str:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return f"RUN-{stamp}-{uuid4().hex[:4]}"


def _write_quarantine_file(
    quarantine_dir: Path,
    run_id: str,
    quarantined_rows: list[dict],
) -> Path | None:
    if not quarantined_rows:
        return None
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    out_path = quarantine_dir / f"{run_id}_quarantine.csv"
    serializable = [
        {
            "source_name": item["source_name"],
            "source_row": item["source_row"],
            "record_identifier": item["record_identifier"],
            "issue_type": item["issue_type"],
            "field_name": item["field_name"],
            "issue_detail": item["issue_detail"],
            "raw_payload": json.dumps(item["raw_payload"], default=str),
        }
        for item in quarantined_rows
    ]
    pd.DataFrame(serializable).to_csv(out_path, index=False)
    return out_path


def run_etl_pipeline(
    *,
    db_config: DbConfig | None = None,
    path_config: PathConfig | None = None,
    input_dir: Path | None = None,
) -> RunSummary:
    """Execute the full multi-source ETL pipeline and persist audit logs to MySQL."""
    cfg_db = db_config or load_db_config()
    cfg_paths = path_config or get_path_config()
    source_dir = input_dir or cfg_paths.sample_data_dir

    run_id = _generate_run_id()
    started_at = datetime.now()
    source_files_label = "campaigns.csv, web_events.csv, crm_leads.csv"

    logger.info("Starting ETL run %s from %s", run_id, source_dir)

    with get_connection(cfg_db, use_database=True) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO etl_runs (run_id, started_at, status, source_files)
            VALUES (%s, %s, %s, %s)
            """,
            (run_id, started_at, "RUNNING", source_files_label),
        )
        conn.commit()
        cursor.close()

        try:
            # 1. Ingestion
            raw_campaigns = read_source_csv(source_dir / "campaigns.csv", "campaigns")
            raw_web_events = read_source_csv(source_dir / "web_events.csv", "web_events")
            raw_leads = read_source_csv(source_dir / "crm_leads.csv", "crm_leads")
            rows_read = len(raw_campaigns) + len(raw_web_events) + len(raw_leads)

            # 2. Clean (normalize) -> Validate -> Deduplicate (campaigns first for FK reference)
            norm_campaigns = normalize_campaigns(raw_campaigns)
            valid_campaigns, q_campaigns, dq_campaigns = validate_campaigns(norm_campaigns)
            clean_campaigns, dedupe_dq_campaigns = deduplicate_records(
                valid_campaigns,
                source_name="campaigns",
                key_columns=["campaign_id", "metric_date"],
                sort_by=["_source_row"],
            )
            valid_campaign_ids = set(clean_campaigns["campaign_id"].tolist()) if not clean_campaigns.empty else set()

            norm_web = normalize_web_events(raw_web_events)
            valid_web, q_web, dq_web = validate_web_events(norm_web, valid_campaign_ids)
            clean_web, dedupe_dq_web = deduplicate_records(
                valid_web,
                source_name="web_events",
                key_columns=["event_id"],
                sort_by=["_source_row"],
            )

            norm_leads = normalize_crm_leads(raw_leads)
            valid_leads, q_leads, dq_leads = validate_crm_leads(norm_leads, valid_campaign_ids)
            clean_leads, dedupe_dq_leads = deduplicate_records(
                valid_leads,
                source_name="crm_leads",
                key_columns=["lead_id"],
                sort_by=["updated_at", "_source_row"],
            )

            all_quarantined = q_campaigns + q_web + q_leads
            all_dq_issues: list[DataQualityIssue] = (
                dq_campaigns
                + dedupe_dq_campaigns
                + dq_web
                + dedupe_dq_web
                + dq_leads
                + dedupe_dq_leads
            )

            duplicates_removed = len(dedupe_dq_campaigns) + len(dedupe_dq_web) + len(dedupe_dq_leads)
            rows_quarantined = len(all_quarantined)
            rows_valid = len(clean_campaigns) + len(clean_web) + len(clean_leads)

            # 3. Transform to relational table tuples
            dim_campaigns_rows = build_dim_campaigns_rows(clean_campaigns)
            dim_accounts_rows = build_dim_accounts_rows(clean_web, clean_leads)
            fact_perf_rows = build_fact_campaign_performance_rows(clean_campaigns, run_id)
            fact_web_rows = build_fact_web_events_rows(clean_web, run_id)
            fact_leads_rows = build_fact_leads_rows(clean_leads, run_id)

            # 4. Load idempotently into MySQL inside transaction
            execute_many_upsert(conn, UPSERT_DIM_CAMPAIGNS_SQL, dim_campaigns_rows)
            execute_many_upsert(conn, UPSERT_DIM_ACCOUNTS_SQL, dim_accounts_rows)
            execute_many_upsert(conn, UPSERT_FACT_PERF_SQL, fact_perf_rows)
            execute_many_upsert(conn, UPSERT_FACT_WEB_EVENTS_SQL, fact_web_rows)
            execute_many_upsert(conn, UPSERT_FACT_LEADS_SQL, fact_leads_rows)

            dq_rows = [
                (
                    run_id,
                    issue.source_name,
                    issue.record_identifier,
                    issue.issue_type,
                    issue.severity,
                    issue.field_name,
                    issue.issue_detail,
                    issue.raw_payload_snippet,
                )
                for issue in all_dq_issues
            ]
            execute_many_upsert(conn, INSERT_DQ_ISSUE_SQL, dq_rows)

            quarantine_path = _write_quarantine_file(
                cfg_paths.quarantine_dir, run_id, all_quarantined
            )

            rows_loaded = len(fact_perf_rows) + len(fact_web_rows) + len(fact_leads_rows)
            if rows_loaded == 0 and rows_read > 0:
                final_status = "FAILED"
            elif rows_quarantined > 0:
                final_status = "PARTIAL_SUCCESS"
            else:
                final_status = "SUCCESS"

            finished_at = datetime.now()
            duration_sec = round((finished_at - started_at).total_seconds(), 2)
            note = (
                f"{rows_quarantined} rows quarantined; {duplicates_removed} duplicates removed."
                if (rows_quarantined > 0 or duplicates_removed > 0)
                else None
            )

            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE etl_runs
                SET finished_at = %s,
                    duration_sec = %s,
                    status = %s,
                    rows_read = %s,
                    rows_valid = %s,
                    duplicates_removed = %s,
                    rows_quarantined = %s,
                    rows_loaded = %s,
                    error_message = %s
                WHERE run_id = %s
                """,
                (
                    finished_at,
                    duration_sec,
                    final_status,
                    rows_read,
                    rows_valid,
                    duplicates_removed,
                    rows_quarantined,
                    rows_loaded,
                    note,
                    run_id,
                ),
            )
            conn.commit()
            cursor.close()

            logger.info(
                "Finished ETL run %s status=%s read=%d valid=%d dupes=%d quarantined=%d loaded=%d",
                run_id,
                final_status,
                rows_read,
                rows_valid,
                duplicates_removed,
                rows_quarantined,
                rows_loaded,
            )

            return RunSummary(
                run_id=run_id,
                status=final_status,
                rows_read=rows_read,
                rows_valid=rows_valid,
                duplicates_removed=duplicates_removed,
                rows_quarantined=rows_quarantined,
                rows_loaded=rows_loaded,
                dim_campaigns_count=len(dim_campaigns_rows),
                dim_accounts_count=len(dim_accounts_rows),
                fact_performance_count=len(fact_perf_rows),
                fact_web_events_count=len(fact_web_rows),
                fact_leads_count=len(fact_leads_rows),
                dq_issues_count=len(all_dq_issues),
                quarantine_file=quarantine_path,
            )
        except Exception as exc:
            conn.rollback()
            finished_at = datetime.now()
            duration_sec = round((finished_at - started_at).total_seconds(), 2)
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE etl_runs
                SET finished_at = %s,
                    duration_sec = %s,
                    status = 'FAILED',
                    error_message = %s
                WHERE run_id = %s
                """,
                (finished_at, duration_sec, str(exc)[:500], run_id),
            )
            conn.commit()
            cursor.close()
            logger.exception("ETL run %s failed", run_id)
            raise


def main() -> None:
    """CLI entrypoint for executing the Marketing Pulse ETL pipeline."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )
    summary = run_etl_pipeline()
    print(f"RUN_ID={summary.run_id}")
    print(f"STATUS={summary.status}")
    print(
        f"COUNTS: read={summary.rows_read} valid={summary.rows_valid} "
        f"duplicates_removed={summary.duplicates_removed} "
        f"quarantined={summary.rows_quarantined} loaded={summary.rows_loaded}"
    )
    print(
        f"TABLES_PAYLOAD: dim_campaigns={summary.dim_campaigns_count} "
        f"dim_accounts={summary.dim_accounts_count} "
        f"fact_campaign_performance={summary.fact_performance_count} "
        f"fact_web_events={summary.fact_web_events_count} "
        f"fact_leads={summary.fact_leads_count} "
        f"dq_issues={summary.dq_issues_count}"
    )
    if summary.quarantine_file:
        print(f"QUARANTINE_FILE={summary.quarantine_file}")


if __name__ == "__main__":
    main()
