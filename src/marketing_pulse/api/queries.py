"""Parameterized read-only MySQL analytics queries backing FastAPI endpoints."""

from datetime import date, datetime
from decimal import Decimal
import math
from typing import Any
from mysql.connector.connection import MySQLConnection

from marketing_pulse.db import fetch_all_dicts

ATTRIBUTION_NOTE = (
    "ROI Formula: (Attributed Revenue - Spend) / Spend using direct campaign_id "
    "attribution on converted CRM leads (is_converted = 1). Unattributed leads "
    "(campaign_id IS NULL) are reported separately. Spend = 0 returns NULL (N/A)."
)

ENGAGEMENT_FORMULA_NOTE = (
    "Deterministic Rule-Based Pulse Score (Not AI): "
    "web_score = (high_intent_events * 15) + (standard_events * 4) "
    "[high_intent IN ('demo_request', 'pricing_view')]; "
    "campaign_score = distinct_campaign_touches * 6; "
    "lead_score = max stage points (Closed-Won=45, Opportunity=35, SQL=25, MQL=15, Lead=5, None=0). "
    "Tiers: High >= 75, Medium 40-74, Low < 40."
)

FUNNEL_ASSUMPTION_NOTE = (
    "Cumulative Snapshot Funnel: fact_leads stores current lead_stage without "
    "historical stage-transition timestamps. Non-disqualified leads at stage k "
    "are counted across stages 1..k. Disqualified leads are excluded from progression "
    "and reported separately."
)


def _to_float(val: Any, default: float | None = 0.0) -> float | None:
    if val is None:
        return default
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _to_int(val: Any, default: int = 0) -> int:
    if val is None:
        return default
    return int(val)


def _compute_roi_pct(revenue: float, spend: float) -> float | None:
    if spend <= 0:
        return None
    return round(((revenue - spend) / spend) * 100.0, 2)


def _fmt_week_label(dt: date | datetime | str) -> str:
    if isinstance(dt, str):
        dt = datetime.strptime(dt[:10], "%Y-%m-%d").date()
    return dt.strftime("%b %d")


def _build_where(clauses: list[str]) -> str:
    return f" WHERE {' AND '.join(clauses)}" if clauses else ""


def get_health_status(conn: MySQLConnection) -> dict[str, Any]:
    fetch_all_dicts(conn, "SELECT 1 AS ok")
    runs = fetch_all_dicts(
        conn,
        """
        SELECT run_id, status, finished_at, rows_loaded
        FROM etl_runs
        ORDER BY started_at DESC
        LIMIT 1
        """,
    )
    latest = runs[0] if runs else None
    latest_run = None
    if latest:
        fin = latest["finished_at"]
        latest_run = {
            "runId": latest["run_id"],
            "status": latest["status"],
            "finishedAt": fin.strftime("%Y-%m-%d %H:%M:%S") if fin else None,
            "rowsLoaded": _to_int(latest["rows_loaded"]),
        }
    return {"status": "ok", "database": "connected", "latestRun": latest_run}


def get_filter_options(conn: MySQLConnection) -> dict[str, list[str]]:
    def _distinct(sql: str, col: str) -> list[str]:
        return [str(r[col]) for r in fetch_all_dicts(conn, sql) if r[col] is not None]

    return {
        "channels": _distinct("SELECT DISTINCT channel FROM dim_campaigns ORDER BY channel", "channel"),
        "regions": _distinct("SELECT DISTINCT region FROM dim_campaigns ORDER BY region", "region"),
        "objectives": _distinct("SELECT DISTINCT objective FROM dim_campaigns ORDER BY objective", "objective"),
        "statuses": _distinct("SELECT DISTINCT status FROM dim_campaigns ORDER BY status", "status"),
        "industries": _distinct("SELECT DISTINCT industry FROM dim_accounts ORDER BY industry", "industry"),
        "companySizes": _distinct(
            "SELECT DISTINCT company_size FROM dim_accounts ORDER BY company_size",
            "company_size",
        ),
        "leadStages": ["Lead", "MQL", "SQL", "Opportunity", "Closed-Won"],
        "leadStatuses": _distinct("SELECT DISTINCT lead_status FROM fact_leads ORDER BY lead_status", "lead_status"),
        "dqSources": _distinct(
            "SELECT DISTINCT source_name FROM data_quality_issues ORDER BY source_name",
            "source_name",
        ),
        "dqIssueTypes": _distinct(
            "SELECT DISTINCT issue_type FROM data_quality_issues ORDER BY issue_type",
            "issue_type",
        ),
    }


def _query_campaign_metrics(
    conn: MySQLConnection,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    channel: str = "all",
    status: str = "all",
    region: str = "all",
    objective: str = "all",
    search: str = "",
) -> list[dict[str, Any]]:
    where_clauses: list[str] = []
    params: list[Any] = []

    if channel != "all":
        where_clauses.append("c.channel = %s")
        params.append(channel)
    if status != "all":
        where_clauses.append("c.status = %s")
        params.append(status)
    if region != "all":
        where_clauses.append("c.region = %s")
        params.append(region)
    if objective != "all":
        where_clauses.append("c.objective = %s")
        params.append(objective)
    if search.strip():
        like_val = f"%{search.strip()}%"
        where_clauses.append("(c.campaign_name LIKE %s OR c.campaign_id LIKE %s)")
        params.extend([like_val, like_val])

    # Unfiltered date window queries the verified Phase 3 view directly.
    if start_date is None and end_date is None:
        sql = f"""
        SELECT
            c.campaign_id, c.campaign_name, c.channel, c.objective, c.status, c.region,
            c.start_date, c.end_date, c.budget, c.active_days, c.impressions, c.clicks,
            c.total_spend AS spend, c.ctr_pct, c.cpc, c.leads_count, c.cpl,
            c.conversions_count, c.conversion_rate_pct, c.attributed_revenue, c.roi_pct
        FROM vw_campaign_metrics c
        {_build_where(where_clauses)}
        ORDER BY c.attributed_revenue DESC, c.campaign_id ASC
        """
        raw_rows = fetch_all_dicts(conn, sql, params)
    else:
        perf_clauses: list[str] = []
        perf_params: list[Any] = []
        lead_clauses: list[str] = ["campaign_id IS NOT NULL"]
        lead_params: list[Any] = []
        if start_date is not None:
            perf_clauses.append("metric_date >= %s")
            perf_params.append(start_date)
            lead_clauses.append("created_date >= %s")
            lead_params.append(start_date)
        if end_date is not None:
            perf_clauses.append("metric_date <= %s")
            perf_params.append(end_date)
            lead_clauses.append("created_date <= %s")
            lead_params.append(end_date)

        sql = f"""
        WITH perf_agg AS (
            SELECT
                campaign_id,
                COUNT(*) AS active_days,
                COALESCE(SUM(impressions), 0) AS impressions,
                COALESCE(SUM(clicks), 0) AS clicks,
                COALESCE(SUM(spend), 0.00) AS total_spend
            FROM fact_campaign_performance
            {_build_where(perf_clauses)}
            GROUP BY campaign_id
        ),
        lead_agg AS (
            SELECT
                campaign_id,
                COUNT(*) AS leads_count,
                COALESCE(SUM(CASE WHEN is_converted = 1 THEN 1 ELSE 0 END), 0) AS conversions_count,
                COALESCE(SUM(CASE WHEN is_converted = 1 THEN revenue_amount ELSE 0.00 END), 0.00) AS attributed_revenue
            FROM fact_leads
            {_build_where(lead_clauses)}
            GROUP BY campaign_id
        )
        SELECT
            c.campaign_id, c.campaign_name, c.channel, c.objective, c.status, c.region,
            c.start_date, c.end_date, c.budget,
            COALESCE(p.active_days, 0) AS active_days,
            COALESCE(p.impressions, 0) AS impressions,
            COALESCE(p.clicks, 0) AS clicks,
            COALESCE(p.total_spend, 0.00) AS spend,
            CASE WHEN COALESCE(p.impressions, 0) > 0 THEN ROUND((p.clicks / p.impressions) * 100, 2) ELSE NULL END AS ctr_pct,
            CASE WHEN COALESCE(p.clicks, 0) > 0 THEN ROUND(p.total_spend / p.clicks, 2) ELSE NULL END AS cpc,
            COALESCE(l.leads_count, 0) AS leads_count,
            CASE WHEN COALESCE(l.leads_count, 0) > 0 THEN ROUND(COALESCE(p.total_spend, 0.00) / l.leads_count, 2) ELSE NULL END AS cpl,
            COALESCE(l.conversions_count, 0) AS conversions_count,
            CASE WHEN COALESCE(l.leads_count, 0) > 0 THEN ROUND((l.conversions_count / l.leads_count) * 100, 2) ELSE NULL END AS conversion_rate_pct,
            COALESCE(l.attributed_revenue, 0.00) AS attributed_revenue,
            CASE WHEN COALESCE(p.total_spend, 0.00) > 0 THEN ROUND(((COALESCE(l.attributed_revenue, 0.00) - p.total_spend) / p.total_spend) * 100, 2) ELSE NULL END AS roi_pct
        FROM dim_campaigns c
        LEFT JOIN perf_agg p ON c.campaign_id = p.campaign_id
        LEFT JOIN lead_agg l ON c.campaign_id = l.campaign_id
        {_build_where(where_clauses)}
        ORDER BY attributed_revenue DESC, c.campaign_id ASC
        """
        raw_rows = fetch_all_dicts(conn, sql, perf_params + lead_params + params)

    return [
        {
            "campaign_id": r["campaign_id"],
            "campaign_name": r["campaign_name"],
            "channel": r["channel"],
            "objective": r["objective"],
            "status": r["status"],
            "region": r["region"],
            "start_date": r["start_date"],
            "end_date": r["end_date"],
            "budget": _to_float(r["budget"], 0.0),
            "active_days": _to_int(r["active_days"]),
            "impressions": _to_int(r["impressions"]),
            "clicks": _to_int(r["clicks"]),
            "ctr_pct": _to_float(r["ctr_pct"], None),
            "spend": _to_float(r["spend"], 0.0),
            "cpc": _to_float(r["cpc"], None),
            "leads_count": _to_int(r["leads_count"]),
            "cpl": _to_float(r["cpl"], None),
            "conversions_count": _to_int(r["conversions_count"]),
            "conversion_rate_pct": _to_float(r["conversion_rate_pct"], None),
            "attributed_revenue": _to_float(r["attributed_revenue"], 0.0),
            "roi_pct": _to_float(r["roi_pct"], None),
        }
        for r in raw_rows
    ]


def _query_performance_trend(
    conn: MySQLConnection,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    channel: str = "all",
    status: str = "all",
    region: str = "all",
    search: str = "",
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if start_date is not None:
        clauses.append("p.metric_date >= %s")
        params.append(start_date)
    if end_date is not None:
        clauses.append("p.metric_date <= %s")
        params.append(end_date)
    if channel != "all":
        clauses.append("c.channel = %s")
        params.append(channel)
    if status != "all":
        clauses.append("c.status = %s")
        params.append(status)
    if region != "all":
        clauses.append("c.region = %s")
        params.append(region)
    if search.strip():
        like_val = f"%{search.strip()}%"
        clauses.append("(c.campaign_name LIKE %s OR c.campaign_id LIKE %s)")
        params.extend([like_val, like_val])

    sql = f"""
    SELECT
        p.metric_date AS dt,
        COALESCE(SUM(p.impressions), 0) AS impressions,
        COALESCE(SUM(p.clicks), 0) AS clicks,
        COALESCE(SUM(p.spend), 0.00) AS spend
    FROM fact_campaign_performance p
    JOIN dim_campaigns c ON p.campaign_id = c.campaign_id
    {_build_where(clauses)}
    GROUP BY p.metric_date
    ORDER BY p.metric_date ASC
    """
    perf_rows = fetch_all_dicts(conn, sql, params)

    lead_clauses: list[str] = ["l.is_converted = 1", "l.campaign_id IS NOT NULL", "l.converted_date IS NOT NULL"]
    lead_params: list[Any] = []
    if start_date is not None:
        lead_clauses.append("l.converted_date >= %s")
        lead_params.append(start_date)
    if end_date is not None:
        lead_clauses.append("l.converted_date <= %s")
        lead_params.append(end_date)
    if channel != "all":
        lead_clauses.append("c.channel = %s")
        lead_params.append(channel)
    if region != "all":
        lead_clauses.append("c.region = %s")
        lead_params.append(region)

    rev_sql = f"""
    SELECT
        l.converted_date AS dt,
        COALESCE(SUM(l.revenue_amount), 0.00) AS attributed_revenue
    FROM fact_leads l
    JOIN dim_campaigns c ON l.campaign_id = c.campaign_id
    {_build_where(lead_clauses)}
    GROUP BY l.converted_date
    ORDER BY l.converted_date ASC
    """
    rev_by_date = {r["dt"]: _to_float(r["attributed_revenue"], 0.0) for r in fetch_all_dicts(conn, rev_sql, lead_params)}

    all_dates = sorted({r["dt"] for r in perf_rows} | set(rev_by_date.keys()))
    perf_by_date = {r["dt"]: r for r in perf_rows}
    return [
        {
            "date": dt,
            "weekLabel": _fmt_week_label(dt),
            "impressions": _to_int(perf_by_date[dt]["impressions"]) if dt in perf_by_date else 0,
            "clicks": _to_int(perf_by_date[dt]["clicks"]) if dt in perf_by_date else 0,
            "spend": _to_float(perf_by_date[dt]["spend"], 0.0) if dt in perf_by_date else 0.0,
            "attributed_revenue": rev_by_date.get(dt, 0.0),
        }
        for dt in all_dates
    ]


def get_overview_data(
    conn: MySQLConnection,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    channel: str = "all",
    region: str = "all",
) -> dict[str, Any]:
    campaign_rows = _query_campaign_metrics(
        conn, start_date=start_date, end_date=end_date, channel=channel, region=region
    )

    total_spend = round(sum(r["spend"] for r in campaign_rows), 2)
    attributed_revenue = round(sum(r["attributed_revenue"] for r in campaign_rows), 2)
    total_leads = sum(r["leads_count"] for r in campaign_rows)
    total_conversions = sum(r["conversions_count"] for r in campaign_rows)
    blended_roi_pct = _compute_roi_pct(attributed_revenue, total_spend)
    conversion_rate_pct = round((total_conversions / total_leads) * 100.0, 2) if total_leads > 0 else 0.0

    # Unattributed revenue reported separately per DEC-006
    split_rows = fetch_all_dicts(
        conn,
        "SELECT attribution_type, total_revenue FROM vw_lead_attribution_split WHERE attribution_type = 'Unattributed'",
    )
    unattributed_revenue = _to_float(split_rows[0]["total_revenue"], 0.0) if split_rows else 0.0

    # Account pulse summary
    acc_clauses: list[str] = []
    acc_params: list[Any] = []
    if region != "all":
        acc_clauses.append("region = %s")
        acc_params.append(region)
    top_accounts_raw = fetch_all_dicts(
        conn,
        f"""
        SELECT account_id, account_name, industry, pulse_score, engagement_tier, converted_leads
        FROM vw_account_pulse
        {_build_where(acc_clauses)}
        ORDER BY pulse_score DESC, account_id ASC
        """,
        acc_params,
    )
    avg_pulse = (
        round(sum(_to_int(a["pulse_score"]) for a in top_accounts_raw) / len(top_accounts_raw), 2)
        if top_accounts_raw
        else 0.0
    )

    latest_run_rows = fetch_all_dicts(
        conn,
        """
        SELECT run_id, status, rows_loaded, rows_quarantined, finished_at
        FROM etl_runs
        ORDER BY started_at DESC
        LIMIT 1
        """,
    )
    latest_run = None
    if latest_run_rows:
        lr = latest_run_rows[0]
        latest_run = {
            "run_id": lr["run_id"],
            "status": lr["status"],
            "rows_loaded": _to_int(lr["rows_loaded"]),
            "rows_quarantined": _to_int(lr["rows_quarantined"]),
            "finished_at": lr["finished_at"],
        }

    # Channel ROI bars from channel totals (never averaged)
    chan_map: dict[str, dict[str, float]] = {}
    for row in campaign_rows:
        entry = chan_map.setdefault(row["channel"], {"spend": 0.0, "revenue": 0.0})
        entry["spend"] += row["spend"]
        entry["revenue"] += row["attributed_revenue"]

    roi_by_channel = [
        {
            "channel": ch,
            "roi_pct": _compute_roi_pct(vals["revenue"], vals["spend"]),
            "spend": round(vals["spend"], 2),
            "revenue": round(vals["revenue"], 2),
        }
        for ch, vals in sorted(chan_map.items())
    ]

    trend_full = _query_performance_trend(
        conn, start_date=start_date, end_date=end_date, channel=channel, region=region
    )

    return {
        "kpis": {
            "totalSpend": total_spend,
            "attributedRevenue": attributed_revenue,
            "unattributedRevenue": unattributed_revenue,
            "blendedRoiPct": blended_roi_pct,
            "totalLeads": total_leads,
            "totalConversions": total_conversions,
            "conversionRatePct": conversion_rate_pct,
            "avgPulseScore": avg_pulse,
            "latestRun": latest_run,
        },
        "trend": [
            {
                "date": t["date"],
                "weekLabel": t["weekLabel"],
                "spend": t["spend"],
                "attributed_revenue": t["attributed_revenue"],
            }
            for t in trend_full
        ],
        "roiByChannel": roi_by_channel,
        "topCampaigns": [
            {
                "campaign_id": c["campaign_id"],
                "campaign_name": c["campaign_name"],
                "channel": c["channel"],
                "spend": c["spend"],
                "attributed_revenue": c["attributed_revenue"],
                "roi_pct": c["roi_pct"],
            }
            for c in campaign_rows[:5]
        ],
        "topAccounts": [
            {
                "account_id": a["account_id"],
                "account_name": a["account_name"],
                "industry": a["industry"],
                "pulse_score": _to_int(a["pulse_score"]),
                "engagement_tier": a["engagement_tier"],
                "converted_leads": _to_int(a["converted_leads"]),
            }
            for a in top_accounts_raw[:5]
        ],
        "attributionNote": ATTRIBUTION_NOTE,
    }


def get_campaigns_data(
    conn: MySQLConnection,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    channel: str = "all",
    status: str = "all",
    region: str = "all",
    search: str = "",
) -> dict[str, Any]:
    rows = _query_campaign_metrics(
        conn,
        start_date=start_date,
        end_date=end_date,
        channel=channel,
        status=status,
        region=region,
        search=search,
    )
    total_spend = round(sum(r["spend"] for r in rows), 2)
    total_impressions = sum(r["impressions"] for r in rows)
    total_clicks = sum(r["clicks"] for r in rows)
    total_revenue = round(sum(r["attributed_revenue"] for r in rows), 2)

    trend_full = _query_performance_trend(
        conn,
        start_date=start_date,
        end_date=end_date,
        channel=channel,
        status=status,
        region=region,
        search=search,
    )

    return {
        "kpis": {
            "activeCount": sum(1 for r in rows if r["status"] == "active"),
            "totalCount": len(rows),
            "totalSpend": total_spend,
            "blendedCtrPct": round((total_clicks / total_impressions) * 100.0, 2) if total_impressions > 0 else 0.0,
            "avgCpc": round(total_spend / total_clicks, 2) if total_clicks > 0 else 0.0,
            "totalRevenue": total_revenue,
            "blendedRoiPct": _compute_roi_pct(total_revenue, total_spend),
        },
        "chartCampaigns": rows[:8],
        "trend": [
            {
                "date": t["date"],
                "weekLabel": t["weekLabel"],
                "impressions": t["impressions"],
                "clicks": t["clicks"],
                "spend": t["spend"],
            }
            for t in trend_full
        ],
        "rows": rows,
        "attributionNote": ATTRIBUTION_NOTE,
    }


def get_accounts_intelligence_data(
    conn: MySQLConnection,
    *,
    industry: str = "all",
    company_size: str = "all",
    region: str = "all",
    tier: str = "all",
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if industry != "all":
        clauses.append("industry = %s")
        params.append(industry)
    if company_size != "all":
        clauses.append("company_size = %s")
        params.append(company_size)
    if region != "all":
        clauses.append("region = %s")
        params.append(region)
    if tier != "all":
        clauses.append("engagement_tier = %s")
        params.append(tier)

    sql = f"""
    SELECT *
    FROM vw_account_pulse
    {_build_where(clauses)}
    ORDER BY pulse_score DESC, account_id ASC
    """
    raw_rows = fetch_all_dicts(conn, sql, params)

    rows = [
        {
            "account_id": r["account_id"],
            "account_name": r["account_name"],
            "industry": r["industry"],
            "company_size": r["company_size"],
            "region": r["region"],
            "web_events_count": _to_int(r["web_events_count"]),
            "high_intent_events": _to_int(r["high_intent_events"]),
            "standard_events": _to_int(r["standard_events"]),
            "campaign_touches": _to_int(r["campaign_touches"]),
            "lead_count": _to_int(r["lead_count"]),
            "converted_leads": _to_int(r["converted_leads"]),
            "highest_lead_stage": r["highest_lead_stage"],
            "web_score": _to_int(r["web_score"]),
            "campaign_score": _to_int(r["campaign_score"]),
            "lead_score": _to_int(r["lead_score"]),
            "pulse_score": _to_int(r["pulse_score"]),
            "engagement_tier": r["engagement_tier"],
            "last_activity_at": str(r["last_activity_at"]),
        }
        for r in raw_rows
    ]

    high_count = sum(1 for r in rows if r["engagement_tier"] == "High")
    med_count = sum(1 for r in rows if r["engagement_tier"] == "Medium")
    low_count = sum(1 for r in rows if r["engagement_tier"] == "Low")
    avg_pulse = round(sum(r["pulse_score"] for r in rows) / len(rows), 2) if rows else 0.0
    converted_accounts = sum(1 for r in rows if r["converted_leads"] > 0)

    return {
        "kpis": {
            "totalAccounts": len(rows),
            "highEngagementCount": high_count,
            "highEngagementPct": round((high_count / len(rows)) * 100.0, 2) if rows else 0.0,
            "avgPulseScore": avg_pulse,
            "convertedAccountsCount": converted_accounts,
        },
        "tierDistribution": [
            {"tier": "High (≥75)", "count": high_count, "color": "#10B981"},
            {"tier": "Medium (40–74)", "count": med_count, "color": "#F59E0B"},
            {"tier": "Low (<40)", "count": low_count, "color": "#64748B"},
        ],
        "topScoreBreakdown": rows[:8],
        "rows": rows,
        "formulaNote": ENGAGEMENT_FORMULA_NOTE,
    }


def get_leads_data(
    conn: MySQLConnection,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    channel: str = "all",
    campaign_id: str = "all",
    stage: str = "all",
    status: str = "all",
    attribution_type: str = "all",
    search: str = "",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if start_date is not None:
        clauses.append("created_date >= %s")
        params.append(start_date)
    if end_date is not None:
        clauses.append("created_date <= %s")
        params.append(end_date)
    if channel != "all":
        clauses.append("channel = %s")
        params.append(channel)
    if campaign_id != "all":
        clauses.append("campaign_id = %s")
        params.append(campaign_id)
    if stage != "all":
        clauses.append("lead_stage = %s")
        params.append(stage)
    if status != "all":
        clauses.append("lead_status = %s")
        params.append(status)
    if attribution_type != "all":
        clauses.append("attribution_type = %s")
        params.append(attribution_type)
    if search.strip():
        like_val = f"%{search.strip()}%"
        clauses.append(
            "(lead_id LIKE %s OR account_name LIKE %s OR COALESCE(campaign_name, '') LIKE %s OR COALESCE(channel, '') LIKE %s)"
        )
        params.extend([like_val, like_val, like_val, like_val])

    all_matching = fetch_all_dicts(
        conn,
        f"""
        SELECT *
        FROM vw_lead_analytics
        {_build_where(clauses)}
        ORDER BY created_date DESC, lead_id ASC
        """,
        params,
    )

    total_items = len(all_matching)
    total_pages = max(1, math.ceil(total_items / page_size))
    offset = (page - 1) * page_size
    paged_raw = all_matching[offset : offset + page_size]

    qualified_stages = {"MQL", "SQL", "Opportunity", "Closed-Won"}
    qualified_count = sum(1 for r in all_matching if r["lead_stage"] in qualified_stages)
    disqualified_count = sum(1 for r in all_matching if r["lead_status"] == "Disqualified")
    converted_rows = [r for r in all_matching if bool(r["is_converted"])]
    total_revenue = round(sum(_to_float(r["revenue_amount"], 0.0) for r in converted_rows), 2)
    attributed_revenue = round(
        sum(_to_float(r["revenue_amount"], 0.0) for r in converted_rows if r["campaign_id"] is not None),
        2,
    )
    unattributed_revenue = round(
        sum(_to_float(r["revenue_amount"], 0.0) for r in converted_rows if r["campaign_id"] is None),
        2,
    )

    stage_order = ["Lead", "MQL", "SQL", "Opportunity", "Closed-Won"]
    stage_distribution = [
        {"stage": st, "count": sum(1 for r in all_matching if r["lead_stage"] == st)}
        for st in stage_order
    ]

    split_raw = fetch_all_dicts(conn, "SELECT * FROM vw_lead_attribution_split ORDER BY attribution_type")
    attribution_split = [
        {
            "attribution_type": r["attribution_type"],
            "total_leads": _to_int(r["total_leads"]),
            "disqualified_leads": _to_int(r["disqualified_leads"]),
            "converted_leads": _to_int(r["converted_leads"]),
            "conversion_rate_pct": _to_float(r["conversion_rate_pct"], None),
            "total_revenue": _to_float(r["total_revenue"], 0.0),
        }
        for r in split_raw
    ]

    # Lead creation & conversion trend by created_date
    trend_map: dict[date, dict[str, int]] = {}
    for r in all_matching:
        dt = r["created_date"]
        entry = trend_map.setdefault(dt, {"created": 0, "converted": 0})
        entry["created"] += 1
        if bool(r["is_converted"]):
            entry["converted"] += 1
    trend = [
        {
            "date": dt,
            "weekLabel": _fmt_week_label(dt),
            "leads_created": vals["created"],
            "leads_converted": vals["converted"],
        }
        for dt, vals in sorted(trend_map.items())
    ]

    return {
        "kpis": {
            "totalLeads": total_items,
            "qualifiedCount": qualified_count,
            "disqualifiedCount": disqualified_count,
            "conversionRatePct": round((len(converted_rows) / total_items) * 100.0, 2) if total_items > 0 else 0.0,
            "convertedCount": len(converted_rows),
            "totalRevenue": total_revenue,
            "attributedRevenue": attributed_revenue,
            "unattributedRevenue": unattributed_revenue,
            "avgDealValue": round(total_revenue / len(converted_rows), 2) if converted_rows else 0.0,
        },
        "stageDistribution": stage_distribution,
        "attributionSplit": attribution_split,
        "trend": trend,
        "pagination": {
            "page": page,
            "pageSize": page_size,
            "totalItems": total_items,
            "totalPages": total_pages,
        },
        "rows": [
            {
                "lead_id": r["lead_id"],
                "account_id": r["account_id"],
                "account_name": r["account_name"],
                "industry": r["industry"],
                "company_size": r["company_size"],
                "region": r["region"],
                "campaign_id": r["campaign_id"],
                "campaign_name": r["campaign_name"],
                "channel": r["channel"],
                "attribution_type": r["attribution_type"],
                "lead_stage": r["lead_stage"],
                "lead_status": r["lead_status"],
                "is_converted": bool(r["is_converted"]),
                "revenue_amount": _to_float(r["revenue_amount"], 0.0),
                "created_date": r["created_date"],
                "converted_date": r["converted_date"],
                "days_to_convert": _to_int(r["days_to_convert"]) if r["days_to_convert"] is not None else None,
            }
            for r in paged_raw
        ],
    }


def get_channels_data(
    conn: MySQLConnection,
    *,
    channel: str = "all",
    objective: str = "all",
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if channel != "all":
        clauses.append("channel = %s")
        params.append(channel)

    if objective == "all":
        sql = f"""
        SELECT *
        FROM vw_channel_summary
        {_build_where(clauses)}
        ORDER BY attributed_revenue DESC, channel ASC
        """
        raw_rows = fetch_all_dicts(conn, sql, params)
    else:
        clauses.append("objective = %s")
        params.append(objective)
        sql = f"""
        SELECT
            channel,
            COUNT(*) AS campaigns_count,
            COALESCE(SUM(impressions), 0) AS impressions,
            COALESCE(SUM(clicks), 0) AS clicks,
            COALESCE(SUM(total_spend), 0.00) AS total_spend,
            CASE WHEN COALESCE(SUM(impressions), 0) > 0 THEN ROUND((SUM(clicks) / SUM(impressions)) * 100, 2) ELSE NULL END AS ctr_pct,
            COALESCE(SUM(leads_count), 0) AS leads_count,
            CASE WHEN COALESCE(SUM(leads_count), 0) > 0 THEN ROUND(SUM(total_spend) / SUM(leads_count), 2) ELSE NULL END AS cpl,
            COALESCE(SUM(conversions_count), 0) AS conversions_count,
            CASE WHEN COALESCE(SUM(leads_count), 0) > 0 THEN ROUND((SUM(conversions_count) / SUM(leads_count)) * 100, 2) ELSE NULL END AS conversion_rate_pct,
            COALESCE(SUM(attributed_revenue), 0.00) AS attributed_revenue,
            CASE WHEN COALESCE(SUM(total_spend), 0.00) > 0 THEN ROUND(((SUM(attributed_revenue) - SUM(total_spend)) / SUM(total_spend)) * 100, 2) ELSE NULL END AS roi_pct
        FROM vw_campaign_metrics
        {_build_where(clauses)}
        GROUP BY channel
        ORDER BY attributed_revenue DESC, channel ASC
        """
        raw_rows = fetch_all_dicts(conn, sql, params)

    rows = [
        {
            "channel": r["channel"],
            "campaigns_count": _to_int(r["campaigns_count"]),
            "impressions": _to_int(r["impressions"]),
            "clicks": _to_int(r["clicks"]),
            "total_spend": _to_float(r["total_spend"], 0.0),
            "ctr_pct": _to_float(r["ctr_pct"], None),
            "leads_count": _to_int(r["leads_count"]),
            "cpl": _to_float(r["cpl"], None),
            "conversions_count": _to_int(r["conversions_count"]),
            "conversion_rate_pct": _to_float(r["conversion_rate_pct"], None),
            "attributed_revenue": _to_float(r["attributed_revenue"], 0.0),
            "roi_pct": _to_float(r["roi_pct"], None),
        }
        for r in raw_rows
    ]

    paid_roi = [r for r in rows if r["roi_pct"] is not None]
    top_roi = max(paid_roi, key=lambda r: r["roi_pct"]) if paid_roi else None
    paid_cpl = [r for r in rows if r["cpl"] is not None and r["total_spend"] > 0]
    lowest_cpl = min(paid_cpl, key=lambda r: r["cpl"]) if paid_cpl else None

    total_spend = sum(r["total_spend"] for r in rows)
    total_leads = sum(r["leads_count"] for r in rows)

    return {
        "kpis": {
            "topRoiChannel": top_roi["channel"] if top_roi else "N/A",
            "topRoiPct": top_roi["roi_pct"] if top_roi else None,
            "lowestCplChannel": lowest_cpl["channel"] if lowest_cpl else "N/A",
            "lowestCpl": lowest_cpl["cpl"] if lowest_cpl else None,
            "activeChannels": len(rows),
            "blendedCpl": round(total_spend / total_leads, 2) if total_leads > 0 else 0.0,
        },
        "rows": rows,
        "attributionNote": ATTRIBUTION_NOTE,
    }


def get_funnel_data(
    conn: MySQLConnection,
    *,
    channel: str = "all",
    campaign_id: str = "all",
    region: str = "all",
) -> dict[str, Any]:
    if channel == "all" and campaign_id == "all" and region == "all":
        raw_stages = fetch_all_dicts(
            conn,
            "SELECT * FROM vw_funnel_stages ORDER BY stage_order ASC",
        )
    else:
        clauses: list[str] = []
        params: list[Any] = []
        if channel != "all":
            clauses.append("channel = %s")
            params.append(channel)
        if campaign_id != "all":
            clauses.append("campaign_id = %s")
            params.append(campaign_id)
        if region != "all":
            clauses.append("region = %s")
            params.append(region)

        sql = f"""
        WITH stage_catalog AS (
            SELECT 1 AS stage_order, 'Lead' AS stage_name
            UNION ALL SELECT 2, 'MQL'
            UNION ALL SELECT 3, 'SQL'
            UNION ALL SELECT 4, 'Opportunity'
            UNION ALL SELECT 5, 'Closed-Won'
        ),
        filtered_leads AS (
            SELECT
                lead_id,
                lead_status,
                CASE lead_stage
                    WHEN 'Lead' THEN 1
                    WHEN 'MQL' THEN 2
                    WHEN 'SQL' THEN 3
                    WHEN 'Opportunity' THEN 4
                    WHEN 'Closed-Won' THEN 5
                    ELSE 0
                END AS stage_rank
            FROM vw_lead_analytics
            {_build_where(clauses)}
        ),
        stage_counts AS (
            SELECT
                sc.stage_order,
                sc.stage_name,
                COALESCE(SUM(CASE WHEN fl.lead_status <> 'Disqualified' AND fl.stage_rank = sc.stage_order THEN 1 ELSE 0 END), 0) AS current_stage_count,
                COALESCE(SUM(CASE WHEN fl.lead_status <> 'Disqualified' AND fl.stage_rank >= sc.stage_order THEN 1 ELSE 0 END), 0) AS cumulative_count,
                COALESCE(SUM(CASE WHEN fl.lead_status = 'Disqualified' AND fl.stage_rank = sc.stage_order THEN 1 ELSE 0 END), 0) AS disqualified_at_stage,
                COALESCE(SUM(CASE WHEN fl.lead_status = 'Disqualified' THEN 1 ELSE 0 END), 0) AS disqualified_leads_total
            FROM stage_catalog sc
            LEFT JOIN filtered_leads fl ON 1 = 1
            GROUP BY sc.stage_order, sc.stage_name
        ),
        with_lag AS (
            SELECT
                stage_order,
                stage_name,
                current_stage_count,
                cumulative_count,
                disqualified_at_stage,
                disqualified_leads_total,
                FIRST_VALUE(cumulative_count) OVER (ORDER BY stage_order) AS top_of_funnel_count,
                LAG(cumulative_count) OVER (ORDER BY stage_order) AS prev_stage_count
            FROM stage_counts
        )
        SELECT
            stage_order,
            stage_name,
            current_stage_count,
            cumulative_count,
            disqualified_at_stage,
            disqualified_leads_total,
            CASE WHEN top_of_funnel_count > 0 THEN ROUND((cumulative_count / top_of_funnel_count) * 100, 2) ELSE NULL END AS pct_of_top_of_funnel,
            CASE WHEN prev_stage_count IS NULL THEN 100.00 WHEN prev_stage_count > 0 THEN ROUND((cumulative_count / prev_stage_count) * 100, 2) ELSE NULL END AS step_conversion_pct,
            CASE WHEN prev_stage_count IS NULL THEN 0 ELSE GREATEST(0, prev_stage_count - cumulative_count) END AS drop_off_count,
            CASE WHEN prev_stage_count IS NULL THEN 0.00 WHEN prev_stage_count > 0 THEN ROUND(((prev_stage_count - cumulative_count) / prev_stage_count) * 100, 2) ELSE NULL END AS drop_off_pct
        FROM with_lag
        ORDER BY stage_order ASC
        """
        raw_stages = fetch_all_dicts(conn, sql, params)

    stages = [
        {
            "stage_order": _to_int(s["stage_order"]),
            "stage_name": s["stage_name"],
            "current_stage_count": _to_int(s["current_stage_count"]),
            "count": _to_int(s["cumulative_count"]),
            "disqualified_at_stage": _to_int(s["disqualified_at_stage"]),
            "disqualified_leads_total": _to_int(s["disqualified_leads_total"]),
            "pct_of_top": _to_float(s["pct_of_top_of_funnel"], None),
            "step_conversion_pct": _to_float(s["step_conversion_pct"], None),
            "drop_off_count": _to_int(s["drop_off_count"]),
            "drop_off_pct": _to_float(s["drop_off_pct"], None),
        }
        for s in raw_stages
    ]

    top_count = stages[0]["count"] if stages else 0
    disq_total = stages[0]["disqualified_leads_total"] if stages else 0
    mql_count = stages[1]["count"] if len(stages) > 1 else 0
    sql_count = stages[2]["count"] if len(stages) > 2 else 0
    won_count = stages[4]["count"] if len(stages) > 4 else 0

    candidates = [s for s in stages[1:] if s["drop_off_pct"] is not None]
    biggest_drop = max(candidates, key=lambda s: s["drop_off_pct"]) if candidates else None

    return {
        "kpis": {
            "topOfFunnelLeads": top_count,
            "disqualifiedLeadsTotal": disq_total,
            "mqlToSqlPct": round((sql_count / mql_count) * 100.0, 2) if mql_count > 0 else 0.0,
            "overallWinRatePct": round((won_count / top_count) * 100.0, 2) if top_count > 0 else 0.0,
            "biggestDropStage": biggest_drop["stage_name"] if biggest_drop else "N/A",
            "biggestDropPct": biggest_drop["drop_off_pct"] if biggest_drop else 0.0,
        },
        "stages": stages,
        "assumptionNote": FUNNEL_ASSUMPTION_NOTE,
    }


def get_pipeline_runs_data(
    conn: MySQLConnection,
    *,
    status: str = "all",
    limit: int = 50,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if status != "all":
        clauses.append("status = %s")
        params.append(status)
    params.append(limit)

    raw_rows = fetch_all_dicts(
        conn,
        f"""
        SELECT *
        FROM etl_runs
        {_build_where(clauses)}
        ORDER BY started_at DESC
        LIMIT %s
        """,
        params,
    )

    rows = [
        {
            "run_id": r["run_id"],
            "started_at": r["started_at"],
            "finished_at": r["finished_at"],
            "duration_sec": _to_float(r["duration_sec"], None),
            "status": r["status"],
            "source_files": r["source_files"],
            "rows_read": _to_int(r["rows_read"]),
            "rows_valid": _to_int(r["rows_valid"]),
            "duplicates_removed": _to_int(r["duplicates_removed"]),
            "rows_quarantined": _to_int(r["rows_quarantined"]),
            "rows_loaded": _to_int(r["rows_loaded"]),
            "error_message": r["error_message"],
        }
        for r in raw_rows
    ]

    success_count = sum(1 for r in rows if r["status"] in ("SUCCESS", "PARTIAL_SUCCESS"))
    durations = [r["duration_sec"] for r in rows if r["duration_sec"] is not None]
    latest = rows[0] if rows else None

    return {
        "kpis": {
            "totalRuns": len(rows),
            "successRatePct": round((success_count / len(rows)) * 100.0, 2) if rows else 0.0,
            "lastLoaded": latest["rows_loaded"] if latest else 0,
            "lastQuarantined": latest["rows_quarantined"] if latest else 0,
            "avgDurationSec": round(sum(durations) / len(durations), 2) if durations else 0.0,
        },
        "chartRuns": list(reversed(rows)),
        "rows": rows,
    }


def get_data_quality_issues_data(
    conn: MySQLConnection,
    *,
    source_name: str = "all",
    issue_type: str = "all",
    severity: str = "all",
    run_id: str = "all",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    clauses: list[str] = []
    params: list[Any] = []
    if source_name != "all":
        clauses.append("source_name = %s")
        params.append(source_name)
    if issue_type != "all":
        clauses.append("issue_type = %s")
        params.append(issue_type)
    if severity != "all":
        clauses.append("severity = %s")
        params.append(severity)
    if run_id != "all":
        clauses.append("run_id = %s")
        params.append(run_id)

    total_items = _to_int(
        fetch_all_dicts(
            conn,
            f"SELECT COUNT(*) AS cnt FROM data_quality_issues{_build_where(clauses)}",
            params,
        )[0]["cnt"]
    )
    total_pages = max(1, math.ceil(total_items / page_size))
    offset = (page - 1) * page_size

    raw_issues = fetch_all_dicts(
        conn,
        f"""
        SELECT issue_id, run_id, source_name, issue_type, severity, field_name, record_identifier, issue_detail, detected_at
        FROM data_quality_issues
        {_build_where(clauses)}
        ORDER BY issue_id DESC
        LIMIT %s OFFSET %s
        """,
        params + [page_size, offset],
    )

    summary_raw = fetch_all_dicts(
        conn,
        f"""
        SELECT run_id, run_status, source_name, severity, issue_type, issue_count, quarantine_rate_pct, duplicate_rate_pct
        FROM vw_dq_summary
        {_build_where(clauses)}
        ORDER BY started_at DESC, source_name ASC, severity ASC
        """,
        params,
    )

    # Aggregate issues by source & severity across all matching issues
    source_agg = fetch_all_dicts(
        conn,
        f"""
        SELECT
            source_name,
            COALESCE(SUM(CASE WHEN severity = 'ERROR' THEN 1 ELSE 0 END), 0) AS err_cnt,
            COALESCE(SUM(CASE WHEN severity = 'WARNING' THEN 1 ELSE 0 END), 0) AS warn_cnt,
            COUNT(*) AS total_cnt
        FROM data_quality_issues
        {_build_where(clauses)}
        GROUP BY source_name
        ORDER BY total_cnt DESC, source_name ASC
        """,
        params,
    )
    issues_by_source = [
        {
            "source": r["source_name"],
            "ERROR": _to_int(r["err_cnt"]),
            "WARNING": _to_int(r["warn_cnt"]),
            "total": _to_int(r["total_cnt"]),
        }
        for r in source_agg
    ]
    top_source = issues_by_source[0] if issues_by_source else None

    runs_raw = fetch_all_dicts(
        conn,
        """
        SELECT run_id, rows_read, rows_quarantined, duplicates_removed
        FROM etl_runs
        ORDER BY started_at ASC
        """,
    )
    total_read = sum(_to_int(r["rows_read"]) for r in runs_raw)
    total_quarantined = sum(_to_int(r["rows_quarantined"]) for r in runs_raw)
    total_duplicates = sum(_to_int(r["duplicates_removed"]) for r in runs_raw)

    quality_trend = [
        {
            "run_id": r["run_id"],
            "quarantine_rate_pct": round((_to_int(r["rows_quarantined"]) / _to_int(r["rows_read"])) * 100.0, 2)
            if _to_int(r["rows_read"]) > 0
            else 0.0,
            "duplicate_rate_pct": round((_to_int(r["duplicates_removed"]) / _to_int(r["rows_read"])) * 100.0, 2)
            if _to_int(r["rows_read"]) > 0
            else 0.0,
        }
        for r in runs_raw
    ]

    return {
        "kpis": {
            "totalIssues": total_items,
            "quarantineRatePct": round((total_quarantined / total_read) * 100.0, 2) if total_read > 0 else 0.0,
            "duplicatesHandled": total_duplicates,
            "topFailingSource": top_source["source"] if top_source else "None",
            "topFailingCount": top_source["total"] if top_source else 0,
        },
        "issuesBySource": issues_by_source,
        "qualityTrend": quality_trend,
        "summaryRows": [
            {
                "run_id": r["run_id"],
                "run_status": r["run_status"],
                "source_name": r["source_name"],
                "severity": r["severity"],
                "issue_type": r["issue_type"],
                "issue_count": _to_int(r["issue_count"]),
                "quarantine_rate_pct": _to_float(r["quarantine_rate_pct"], None),
                "duplicate_rate_pct": _to_float(r["duplicate_rate_pct"], None),
            }
            for r in summary_raw
        ],
        "pagination": {
            "page": page,
            "pageSize": page_size,
            "totalItems": total_items,
            "totalPages": total_pages,
        },
        "rows": [
            {
                "issue_id": _to_int(r["issue_id"]),
                "run_id": r["run_id"],
                "source_name": r["source_name"],
                "issue_type": r["issue_type"],
                "severity": r["severity"],
                "field_name": r["field_name"],
                "record_identifier": r["record_identifier"],
                "issue_detail": r["issue_detail"],
                "detected_at": r["detected_at"],
            }
            for r in raw_issues
        ],
    }
