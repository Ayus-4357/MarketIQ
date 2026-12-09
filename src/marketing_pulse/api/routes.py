"""Read-only FastAPI endpoints for Marketing Pulse analytics and observability."""

from datetime import date
from typing import Callable, TypeVar
from fastapi import APIRouter, Depends, HTTPException, Query
from mysql.connector.connection import MySQLConnection

from marketing_pulse.api import queries
from marketing_pulse.api.dependencies import get_current_user
from marketing_pulse.api.schemas import (
    AccountsIntelligenceResponse,
    AttributionTypeFilter,
    CampaignStatusFilter,
    CampaignsResponse,
    ChannelsResponse,
    DataQualityResponse,
    DqSeverityFilter,
    DqSourceFilter,
    EngagementTierFilter,
    FilterOptionsResponse,
    FunnelResponse,
    HealthResponse,
    LeadStageFilter,
    LeadStatusFilter,
    LeadsResponse,
    OverviewResponse,
    PipelineRunsResponse,
    RunStatusFilter,
)
from marketing_pulse.config import load_db_config
from marketing_pulse.db import get_connection

public_router = APIRouter(prefix="/api/v1", tags=["Health"])
router = APIRouter(
    prefix="/api/v1",
    tags=["Marketing Pulse Analytics"],
    dependencies=[Depends(get_current_user)],
)

T = TypeVar("T")


def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="start_date must be earlier than or equal to end_date.",
        )


def _run_db_query(fn: Callable[[MySQLConnection], T]) -> T:
    try:
        cfg = load_db_config()
        with get_connection(cfg, use_database=True) as conn:
            return fn(conn)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Database service unavailable.",
        ) from exc


@public_router.get("/health", response_model=HealthResponse)
def health_check() -> dict:
    """Verify MySQL connectivity and report latest ETL run freshness."""
    return _run_db_query(queries.get_health_status)


@router.get("/filters", response_model=FilterOptionsResponse)
def filter_options() -> dict:
    """Return distinct filter options directly from MySQL tables."""
    return _run_db_query(queries.get_filter_options)


@router.get("/overview", response_model=OverviewResponse)
def overview(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    channel: str = Query(default="all", min_length=1, max_length=60),
    region: str = Query(default="all", min_length=1, max_length=60),
) -> dict:
    """Executive overview KPIs, trends, channel ROI, and top campaigns/accounts."""
    _validate_date_range(start_date, end_date)
    return _run_db_query(
        lambda conn: queries.get_overview_data(
            conn,
            start_date=start_date,
            end_date=end_date,
            channel=channel,
            region=region,
        )
    )


@router.get("/campaigns", response_model=CampaignsResponse)
def campaigns(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    channel: str = Query(default="all", min_length=1, max_length=60),
    status: CampaignStatusFilter = Query(default="all"),
    region: str = Query(default="all", min_length=1, max_length=60),
    search: str = Query(default="", max_length=120),
) -> dict:
    """Campaign performance analytics, spend vs revenue, and ROI."""
    _validate_date_range(start_date, end_date)
    return _run_db_query(
        lambda conn: queries.get_campaigns_data(
            conn,
            start_date=start_date,
            end_date=end_date,
            channel=channel,
            status=status,
            region=region,
            search=search,
        )
    )


@router.get("/accounts/intelligence", response_model=AccountsIntelligenceResponse)
def accounts_intelligence(
    industry: str = Query(default="all", min_length=1, max_length=80),
    company_size: str = Query(default="all", min_length=1, max_length=40),
    region: str = Query(default="all", min_length=1, max_length=60),
    tier: EngagementTierFilter = Query(default="all"),
) -> dict:
    """Explainable rule-based account engagement scores and tiers."""
    return _run_db_query(
        lambda conn: queries.get_accounts_intelligence_data(
            conn,
            industry=industry,
            company_size=company_size,
            region=region,
            tier=tier,
        )
    )


@router.get("/leads", response_model=LeadsResponse)
def leads(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    channel: str = Query(default="all", min_length=1, max_length=60),
    campaign_id: str = Query(default="all", min_length=1, max_length=32),
    stage: LeadStageFilter = Query(default="all"),
    status: LeadStatusFilter = Query(default="all"),
    attribution_type: AttributionTypeFilter = Query(default="all"),
    search: str = Query(default="", max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    """CRM lead analytics with attributed vs unattributed reconciliation and pagination."""
    _validate_date_range(start_date, end_date)
    return _run_db_query(
        lambda conn: queries.get_leads_data(
            conn,
            start_date=start_date,
            end_date=end_date,
            channel=channel,
            campaign_id=campaign_id,
            stage=stage,
            status=status,
            attribution_type=attribution_type,
            search=search,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/channels", response_model=ChannelsResponse)
def channels(
    channel: str = Query(default="all", min_length=1, max_length=60),
    objective: str = Query(default="all", min_length=1, max_length=80),
) -> dict:
    """Channel performance comparison with ROI computed from channel totals."""
    return _run_db_query(
        lambda conn: queries.get_channels_data(
            conn,
            channel=channel,
            objective=objective,
        )
    )


@router.get("/funnel", response_model=FunnelResponse)
def funnel(
    channel: str = Query(default="all", min_length=1, max_length=60),
    campaign_id: str = Query(default="all", min_length=1, max_length=32),
    region: str = Query(default="all", min_length=1, max_length=60),
) -> dict:
    """Cumulative snapshot funnel excluding disqualified leads from progression."""
    return _run_db_query(
        lambda conn: queries.get_funnel_data(
            conn,
            channel=channel,
            campaign_id=campaign_id,
            region=region,
        )
    )


@router.get("/pipeline/runs", response_model=PipelineRunsResponse)
def pipeline_runs(
    status: RunStatusFilter = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=100),
) -> dict:
    """ETL execution history and throughput metrics."""
    return _run_db_query(
        lambda conn: queries.get_pipeline_runs_data(
            conn,
            status=status,
            limit=limit,
        )
    )


@router.get("/data-quality/issues", response_model=DataQualityResponse)
def data_quality_issues(
    source_name: DqSourceFilter = Query(default="all"),
    issue_type: str = Query(default="all", min_length=1, max_length=60),
    severity: DqSeverityFilter = Query(default="all"),
    run_id: str = Query(default="all", min_length=1, max_length=40),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    """Data quality summary, quarantine rates, and paginated issue ledger."""
    return _run_db_query(
        lambda conn: queries.get_data_quality_issues_data(
            conn,
            source_name=source_name,
            issue_type=issue_type,
            severity=severity,
            run_id=run_id,
            page=page,
            page_size=page_size,
        )
    )
