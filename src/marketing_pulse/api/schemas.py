"""Pydantic v2 response schemas and validated filter types for Marketing Pulse API."""

from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel

CampaignStatusFilter = Literal["all", "active", "paused", "completed"]
EngagementTierFilter = Literal["all", "High", "Medium", "Low"]
LeadStageFilter = Literal["all", "Lead", "MQL", "SQL", "Opportunity", "Closed-Won"]
LeadStatusFilter = Literal["all", "New", "Nurturing", "Qualified", "Open", "Converted", "Disqualified"]
AttributionTypeFilter = Literal["all", "Campaign-Attributed", "Unattributed"]
RunStatusFilter = Literal["all", "RUNNING", "SUCCESS", "PARTIAL_SUCCESS", "FAILED"]
DqSourceFilter = Literal["all", "campaigns", "web_events", "crm_leads"]
DqSeverityFilter = Literal["all", "ERROR", "WARNING"]


class FreshnessSummary(BaseModel):
    runId: str | None = None
    status: str
    finishedAt: str | None = None
    rowsLoaded: int = 0


class HealthResponse(BaseModel):
    status: str
    database: str
    latestRun: FreshnessSummary | None = None


class FilterOptionsResponse(BaseModel):
    channels: list[str]
    regions: list[str]
    objectives: list[str]
    statuses: list[str]
    industries: list[str]
    companySizes: list[str]
    leadStages: list[str]
    leadStatuses: list[str]
    dqSources: list[str]
    dqIssueTypes: list[str]


class PaginationMeta(BaseModel):
    page: int
    pageSize: int
    totalItems: int
    totalPages: int


class OverviewRunBadge(BaseModel):
    run_id: str
    status: str
    rows_loaded: int
    rows_quarantined: int
    finished_at: datetime | None = None


class OverviewKpis(BaseModel):
    totalSpend: float
    attributedRevenue: float
    unattributedRevenue: float
    blendedRoiPct: float | None = None
    totalLeads: int
    totalConversions: int
    conversionRatePct: float
    avgPulseScore: float
    latestRun: OverviewRunBadge | None = None


class OverviewTrendPoint(BaseModel):
    date: date
    weekLabel: str
    spend: float
    attributed_revenue: float


class ChannelRoiBar(BaseModel):
    channel: str
    roi_pct: float | None = None
    spend: float
    revenue: float


class OverviewTopCampaign(BaseModel):
    campaign_id: str
    campaign_name: str
    channel: str
    spend: float
    attributed_revenue: float
    roi_pct: float | None = None


class OverviewTopAccount(BaseModel):
    account_id: str
    account_name: str
    industry: str
    pulse_score: int
    engagement_tier: str
    converted_leads: int


class OverviewResponse(BaseModel):
    kpis: OverviewKpis
    trend: list[OverviewTrendPoint]
    roiByChannel: list[ChannelRoiBar]
    topCampaigns: list[OverviewTopCampaign]
    topAccounts: list[OverviewTopAccount]
    attributionNote: str


class CampaignsKpis(BaseModel):
    activeCount: int
    totalCount: int
    totalSpend: float
    blendedCtrPct: float
    avgCpc: float
    totalRevenue: float
    blendedRoiPct: float | None = None


class CampaignRow(BaseModel):
    campaign_id: str
    campaign_name: str
    channel: str
    objective: str
    status: str
    region: str
    start_date: date
    end_date: date | None = None
    budget: float
    active_days: int
    impressions: int
    clicks: int
    ctr_pct: float | None = None
    spend: float
    cpc: float | None = None
    leads_count: int
    cpl: float | None = None
    conversions_count: int
    conversion_rate_pct: float | None = None
    attributed_revenue: float
    roi_pct: float | None = None


class CampaignTrendPoint(BaseModel):
    date: date
    weekLabel: str
    impressions: int
    clicks: int
    spend: float


class CampaignsResponse(BaseModel):
    kpis: CampaignsKpis
    chartCampaigns: list[CampaignRow]
    trend: list[CampaignTrendPoint]
    rows: list[CampaignRow]
    attributionNote: str


class AccountsKpis(BaseModel):
    totalAccounts: int
    highEngagementCount: int
    highEngagementPct: float
    avgPulseScore: float
    convertedAccountsCount: int


class TierDistributionItem(BaseModel):
    tier: str
    count: int
    color: str


class AccountPulseRow(BaseModel):
    account_id: str
    account_name: str
    industry: str
    company_size: str
    region: str
    web_events_count: int
    high_intent_events: int
    standard_events: int
    campaign_touches: int
    lead_count: int
    converted_leads: int
    highest_lead_stage: str
    web_score: int
    campaign_score: int
    lead_score: int
    pulse_score: int
    engagement_tier: str
    last_activity_at: str


class AccountsIntelligenceResponse(BaseModel):
    kpis: AccountsKpis
    tierDistribution: list[TierDistributionItem]
    topScoreBreakdown: list[AccountPulseRow]
    rows: list[AccountPulseRow]
    formulaNote: str


class LeadsKpis(BaseModel):
    totalLeads: int
    qualifiedCount: int
    disqualifiedCount: int
    conversionRatePct: float
    convertedCount: int
    totalRevenue: float
    attributedRevenue: float
    unattributedRevenue: float
    avgDealValue: float


class LeadStageDistributionItem(BaseModel):
    stage: str
    count: int


class LeadAttributionSplitRow(BaseModel):
    attribution_type: str
    total_leads: int
    disqualified_leads: int
    converted_leads: int
    conversion_rate_pct: float | None = None
    total_revenue: float


class LeadTrendPoint(BaseModel):
    date: date
    weekLabel: str
    leads_created: int
    leads_converted: int


class LeadRow(BaseModel):
    lead_id: str
    account_id: str
    account_name: str
    industry: str
    company_size: str
    region: str
    campaign_id: str | None = None
    campaign_name: str
    channel: str
    attribution_type: str
    lead_stage: str
    lead_status: str
    is_converted: bool
    revenue_amount: float
    created_date: date
    converted_date: date | None = None
    days_to_convert: int | None = None


class LeadsResponse(BaseModel):
    kpis: LeadsKpis
    stageDistribution: list[LeadStageDistributionItem]
    attributionSplit: list[LeadAttributionSplitRow]
    trend: list[LeadTrendPoint]
    pagination: PaginationMeta
    rows: list[LeadRow]


class ChannelsKpis(BaseModel):
    topRoiChannel: str
    topRoiPct: float | None = None
    lowestCplChannel: str
    lowestCpl: float | None = None
    activeChannels: int
    blendedCpl: float


class ChannelRow(BaseModel):
    channel: str
    campaigns_count: int
    impressions: int
    clicks: int
    total_spend: float
    ctr_pct: float | None = None
    leads_count: int
    cpl: float | None = None
    conversions_count: int
    conversion_rate_pct: float | None = None
    attributed_revenue: float
    roi_pct: float | None = None


class ChannelsResponse(BaseModel):
    kpis: ChannelsKpis
    rows: list[ChannelRow]
    attributionNote: str


class FunnelKpis(BaseModel):
    topOfFunnelLeads: int
    disqualifiedLeadsTotal: int
    mqlToSqlPct: float
    overallWinRatePct: float
    biggestDropStage: str
    biggestDropPct: float


class FunnelStageRow(BaseModel):
    stage_order: int
    stage_name: str
    current_stage_count: int
    count: int
    disqualified_at_stage: int
    disqualified_leads_total: int
    pct_of_top: float | None = None
    step_conversion_pct: float | None = None
    drop_off_count: int
    drop_off_pct: float | None = None


class FunnelResponse(BaseModel):
    kpis: FunnelKpis
    stages: list[FunnelStageRow]
    assumptionNote: str


class PipelineKpis(BaseModel):
    totalRuns: int
    successRatePct: float
    lastLoaded: int
    lastQuarantined: int
    avgDurationSec: float


class EtlRunRow(BaseModel):
    run_id: str
    started_at: datetime
    finished_at: datetime | None = None
    duration_sec: float | None = None
    status: str
    source_files: str
    rows_read: int
    rows_valid: int
    duplicates_removed: int
    rows_quarantined: int
    rows_loaded: int
    error_message: str | None = None


class PipelineRunsResponse(BaseModel):
    kpis: PipelineKpis
    chartRuns: list[EtlRunRow]
    rows: list[EtlRunRow]


class DataQualityKpis(BaseModel):
    totalIssues: int
    quarantineRatePct: float
    duplicatesHandled: int
    topFailingSource: str
    topFailingCount: int


class DqIssuesBySourceItem(BaseModel):
    source: str
    ERROR: int
    WARNING: int
    total: int


class DqQualityTrendItem(BaseModel):
    run_id: str
    quarantine_rate_pct: float
    duplicate_rate_pct: float


class DqSummaryRow(BaseModel):
    run_id: str
    run_status: str
    source_name: str | None = None
    severity: str | None = None
    issue_type: str | None = None
    issue_count: int
    quarantine_rate_pct: float | None = None
    duplicate_rate_pct: float | None = None


class DqIssueRow(BaseModel):
    issue_id: int
    run_id: str
    source_name: str
    issue_type: str
    severity: str
    field_name: str | None = None
    record_identifier: str | None = None
    issue_detail: str
    detected_at: datetime


class DataQualityResponse(BaseModel):
    kpis: DataQualityKpis
    issuesBySource: list[DqIssuesBySourceItem]
    qualityTrend: list[DqQualityTrendItem]
    summaryRows: list[DqSummaryRow]
    pagination: PaginationMeta
    rows: list[DqIssueRow]
