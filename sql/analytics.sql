-- ============================================================================
-- Marketing Pulse — MySQL 8.0 Analytical Views (Phase 3)
-- ============================================================================
-- Views defined (7):
--   1. vw_campaign_metrics
--   2. vw_account_pulse
--   3. vw_channel_summary
--   4. vw_lead_analytics
--   5. vw_lead_attribution_split
--   6. vw_funnel_stages
--   7. vw_dq_summary
--
-- Key Modeling & Metric Rules:
--   * Pre-aggregate fact tables per key before joining to avoid Cartesian fan-out.
--   * ROI = (Attributed Revenue - Spend) / Spend; returns NULL when Spend = 0.
--   * Direct campaign_id attribution on converted leads (is_converted = 1);
--     unattributed leads (campaign_id IS NULL) are tracked separately.
--   * Account Pulse Score is strictly deterministic & rule-based (not AI).
--   * Funnel stages use cumulative progression over non-disqualified leads
--     because fact_leads stores current stage snapshot without transition history.
-- ============================================================================

USE marketing_pulse;

-- ----------------------------------------------------------------------------
-- 1. Campaign Performance Analytics
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_campaign_metrics AS
WITH perf_agg AS (
    SELECT
        campaign_id,
        COUNT(*) AS active_days,
        COALESCE(SUM(impressions), 0) AS impressions,
        COALESCE(SUM(clicks), 0) AS clicks,
        COALESCE(SUM(spend), 0.00) AS total_spend
    FROM fact_campaign_performance
    GROUP BY campaign_id
),
lead_agg AS (
    SELECT
        campaign_id,
        COUNT(*) AS leads_count,
        COALESCE(SUM(CASE WHEN is_converted = 1 THEN 1 ELSE 0 END), 0) AS conversions_count,
        COALESCE(SUM(CASE WHEN is_converted = 1 THEN revenue_amount ELSE 0.00 END), 0.00) AS attributed_revenue
    FROM fact_leads
    WHERE campaign_id IS NOT NULL
    GROUP BY campaign_id
)
SELECT
    c.campaign_id,
    c.campaign_name,
    c.channel,
    c.objective,
    c.status,
    c.region,
    c.start_date,
    c.end_date,
    c.budget,
    COALESCE(p.active_days, 0) AS active_days,
    COALESCE(p.impressions, 0) AS impressions,
    COALESCE(p.clicks, 0) AS clicks,
    COALESCE(p.total_spend, 0.00) AS total_spend,
    CASE
        WHEN COALESCE(p.impressions, 0) > 0
        THEN ROUND((p.clicks / p.impressions) * 100, 2)
        ELSE NULL
    END AS ctr_pct,
    CASE
        WHEN COALESCE(p.clicks, 0) > 0
        THEN ROUND(p.total_spend / p.clicks, 2)
        ELSE NULL
    END AS cpc,
    COALESCE(l.leads_count, 0) AS leads_count,
    CASE
        WHEN COALESCE(l.leads_count, 0) > 0
        THEN ROUND(COALESCE(p.total_spend, 0.00) / l.leads_count, 2)
        ELSE NULL
    END AS cpl,
    COALESCE(l.conversions_count, 0) AS conversions_count,
    CASE
        WHEN COALESCE(l.leads_count, 0) > 0
        THEN ROUND((l.conversions_count / l.leads_count) * 100, 2)
        ELSE NULL
    END AS conversion_rate_pct,
    COALESCE(l.attributed_revenue, 0.00) AS attributed_revenue,
    CASE
        WHEN COALESCE(p.total_spend, 0.00) > 0
        THEN ROUND(((COALESCE(l.attributed_revenue, 0.00) - p.total_spend) / p.total_spend) * 100, 2)
        ELSE NULL
    END AS roi_pct
FROM dim_campaigns c
LEFT JOIN perf_agg p ON c.campaign_id = p.campaign_id
LEFT JOIN lead_agg l ON c.campaign_id = l.campaign_id;

-- ----------------------------------------------------------------------------
-- 2. Explainable Rule-Based Account Engagement Score (Not AI)
-- ----------------------------------------------------------------------------
-- Formula preserved from docs/FRONTEND_DESIGN_SPEC.md:
--   web_score      = (high_intent_events * 15) + (standard_events * 4)
--                    where high_intent_events IN ('demo_request', 'pricing_view')
--   campaign_score = distinct_campaign_touches * 6
--   lead_score     = max stage points across account leads:
--                    Closed-Won=45, Opportunity=35, SQL=25, MQL=15, Lead=5, None=0
--   pulse_score    = web_score + campaign_score + lead_score
--   tiers          = High (>= 75), Medium (40-74), Low (< 40)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_account_pulse AS
WITH web_agg AS (
    SELECT
        account_id,
        COUNT(*) AS web_events_count,
        COALESCE(SUM(CASE WHEN event_type IN ('demo_request', 'pricing_view') THEN 1 ELSE 0 END), 0) AS high_intent_events,
        COALESCE(SUM(CASE WHEN event_type NOT IN ('demo_request', 'pricing_view') THEN 1 ELSE 0 END), 0) AS standard_events,
        MAX(event_timestamp) AS last_web_activity_at
    FROM fact_web_events
    GROUP BY account_id
),
touch_union AS (
    SELECT account_id, campaign_id
    FROM fact_web_events
    WHERE campaign_id IS NOT NULL
    UNION
    SELECT account_id, campaign_id
    FROM fact_leads
    WHERE campaign_id IS NOT NULL
),
touch_agg AS (
    SELECT
        account_id,
        COUNT(DISTINCT campaign_id) AS campaign_touches
    FROM touch_union
    GROUP BY account_id
),
lead_agg AS (
    SELECT
        account_id,
        COUNT(*) AS lead_count,
        COALESCE(SUM(CASE WHEN is_converted = 1 THEN 1 ELSE 0 END), 0) AS converted_leads,
        MAX(
            CASE lead_stage
                WHEN 'Closed-Won' THEN 5
                WHEN 'Opportunity' THEN 4
                WHEN 'SQL' THEN 3
                WHEN 'MQL' THEN 2
                WHEN 'Lead' THEN 1
                ELSE 0
            END
        ) AS max_stage_rank,
        MAX(updated_at) AS last_lead_activity_at
    FROM fact_leads
    GROUP BY account_id
),
scored AS (
    SELECT
        a.account_id,
        a.account_name,
        a.industry,
        a.company_size,
        a.region,
        COALESCE(w.web_events_count, 0) AS web_events_count,
        COALESCE(w.high_intent_events, 0) AS high_intent_events,
        COALESCE(w.standard_events, 0) AS standard_events,
        COALESCE(t.campaign_touches, 0) AS campaign_touches,
        COALESCE(l.lead_count, 0) AS lead_count,
        COALESCE(l.converted_leads, 0) AS converted_leads,
        CASE COALESCE(l.max_stage_rank, 0)
            WHEN 5 THEN 'Closed-Won'
            WHEN 4 THEN 'Opportunity'
            WHEN 3 THEN 'SQL'
            WHEN 2 THEN 'MQL'
            WHEN 1 THEN 'Lead'
            ELSE 'None'
        END AS highest_lead_stage,
        (COALESCE(w.high_intent_events, 0) * 15) + (COALESCE(w.standard_events, 0) * 4) AS web_score,
        COALESCE(t.campaign_touches, 0) * 6 AS campaign_score,
        CASE COALESCE(l.max_stage_rank, 0)
            WHEN 5 THEN 45
            WHEN 4 THEN 35
            WHEN 3 THEN 25
            WHEN 2 THEN 15
            WHEN 1 THEN 5
            ELSE 0
        END AS lead_score,
        GREATEST(
            COALESCE(w.last_web_activity_at, '1970-01-01 00:00:00'),
            COALESCE(l.last_lead_activity_at, '1970-01-01 00:00:00')
        ) AS last_activity_at
    FROM dim_accounts a
    LEFT JOIN web_agg w ON a.account_id = w.account_id
    LEFT JOIN touch_agg t ON a.account_id = t.account_id
    LEFT JOIN lead_agg l ON a.account_id = l.account_id
)
SELECT
    account_id,
    account_name,
    industry,
    company_size,
    region,
    web_events_count,
    high_intent_events,
    standard_events,
    campaign_touches,
    lead_count,
    converted_leads,
    highest_lead_stage,
    web_score,
    campaign_score,
    lead_score,
    (web_score + campaign_score + lead_score) AS pulse_score,
    CASE
        WHEN (web_score + campaign_score + lead_score) >= 75 THEN 'High'
        WHEN (web_score + campaign_score + lead_score) >= 40 THEN 'Medium'
        ELSE 'Low'
    END AS engagement_tier,
    last_activity_at
FROM scored;

-- ----------------------------------------------------------------------------
-- 3. Channel Performance and ROI (Total Channel Revenue vs Total Channel Spend)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_channel_summary AS
SELECT
    channel,
    COUNT(*) AS campaigns_count,
    COALESCE(SUM(impressions), 0) AS impressions,
    COALESCE(SUM(clicks), 0) AS clicks,
    COALESCE(SUM(total_spend), 0.00) AS total_spend,
    CASE
        WHEN COALESCE(SUM(impressions), 0) > 0
        THEN ROUND((SUM(clicks) / SUM(impressions)) * 100, 2)
        ELSE NULL
    END AS ctr_pct,
    COALESCE(SUM(leads_count), 0) AS leads_count,
    CASE
        WHEN COALESCE(SUM(leads_count), 0) > 0
        THEN ROUND(SUM(total_spend) / SUM(leads_count), 2)
        ELSE NULL
    END AS cpl,
    COALESCE(SUM(conversions_count), 0) AS conversions_count,
    CASE
        WHEN COALESCE(SUM(leads_count), 0) > 0
        THEN ROUND((SUM(conversions_count) / SUM(leads_count)) * 100, 2)
        ELSE NULL
    END AS conversion_rate_pct,
    COALESCE(SUM(attributed_revenue), 0.00) AS attributed_revenue,
    CASE
        WHEN COALESCE(SUM(total_spend), 0.00) > 0
        THEN ROUND(((SUM(attributed_revenue) - SUM(total_spend)) / SUM(total_spend)) * 100, 2)
        ELSE NULL
    END AS roi_pct
FROM vw_campaign_metrics
GROUP BY channel;

-- ----------------------------------------------------------------------------
-- 4. Lead Conversion Analytics (Row-Level Enriched View)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_lead_analytics AS
SELECT
    l.lead_id,
    l.account_id,
    a.account_name,
    a.industry,
    a.company_size,
    a.region,
    l.campaign_id,
    COALESCE(c.campaign_name, 'Unattributed / Direct') AS campaign_name,
    COALESCE(c.channel, 'Unattributed') AS channel,
    CASE
        WHEN l.campaign_id IS NOT NULL THEN 'Campaign-Attributed'
        ELSE 'Unattributed'
    END AS attribution_type,
    l.lead_stage,
    l.lead_status,
    l.is_converted,
    l.revenue_amount,
    l.created_date,
    l.converted_date,
    CASE
        WHEN l.is_converted = 1 AND l.converted_date IS NOT NULL
        THEN DATEDIFF(l.converted_date, l.created_date)
        ELSE NULL
    END AS days_to_convert,
    l.updated_at
FROM fact_leads l
JOIN dim_accounts a ON l.account_id = a.account_id
LEFT JOIN dim_campaigns c ON l.campaign_id = c.campaign_id;

-- ----------------------------------------------------------------------------
-- 5. Lead Attribution Split (Reconciles Attributed vs Unattributed Revenue)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_lead_attribution_split AS
SELECT
    CASE
        WHEN campaign_id IS NOT NULL THEN 'Campaign-Attributed'
        ELSE 'Unattributed'
    END AS attribution_type,
    COUNT(*) AS total_leads,
    COALESCE(SUM(CASE WHEN lead_status = 'Disqualified' THEN 1 ELSE 0 END), 0) AS disqualified_leads,
    COALESCE(SUM(CASE WHEN is_converted = 1 THEN 1 ELSE 0 END), 0) AS converted_leads,
    CASE
        WHEN COUNT(*) > 0
        THEN ROUND((SUM(CASE WHEN is_converted = 1 THEN 1 ELSE 0 END) / COUNT(*)) * 100, 2)
        ELSE NULL
    END AS conversion_rate_pct,
    COALESCE(SUM(CASE WHEN is_converted = 1 THEN revenue_amount ELSE 0.00 END), 0.00) AS total_revenue
FROM fact_leads
GROUP BY attribution_type;

-- ----------------------------------------------------------------------------
-- 6. Funnel Drop-Off Analysis (Cumulative Snapshot Progression, Excluding Disqualified)
-- ----------------------------------------------------------------------------
-- Assumption: fact_leads holds current lead_stage snapshots without historical
-- stage transition logs. Non-disqualified leads at stage k are counted as having
-- reached stages 1..k. Disqualified leads are excluded from stage progression and
-- reported separately via disqualified_leads_total.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_funnel_stages AS
WITH stage_catalog AS (
    SELECT 1 AS stage_order, 'Lead' AS stage_name
    UNION ALL SELECT 2, 'MQL'
    UNION ALL SELECT 3, 'SQL'
    UNION ALL SELECT 4, 'Opportunity'
    UNION ALL SELECT 5, 'Closed-Won'
),
lead_ranks AS (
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
    FROM fact_leads
),
stage_counts AS (
    SELECT
        sc.stage_order,
        sc.stage_name,
        COALESCE(SUM(CASE WHEN lr.lead_status <> 'Disqualified' AND lr.stage_rank = sc.stage_order THEN 1 ELSE 0 END), 0) AS current_stage_count,
        COALESCE(SUM(CASE WHEN lr.lead_status <> 'Disqualified' AND lr.stage_rank >= sc.stage_order THEN 1 ELSE 0 END), 0) AS cumulative_count,
        COALESCE(SUM(CASE WHEN lr.lead_status = 'Disqualified' AND lr.stage_rank = sc.stage_order THEN 1 ELSE 0 END), 0) AS disqualified_at_stage,
        COALESCE(SUM(CASE WHEN lr.lead_status = 'Disqualified' THEN 1 ELSE 0 END), 0) AS disqualified_leads_total
    FROM stage_catalog sc
    LEFT JOIN lead_ranks lr ON 1 = 1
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
    CASE
        WHEN top_of_funnel_count > 0
        THEN ROUND((cumulative_count / top_of_funnel_count) * 100, 2)
        ELSE NULL
    END AS pct_of_top_of_funnel,
    CASE
        WHEN prev_stage_count IS NULL THEN 100.00
        WHEN prev_stage_count > 0 THEN ROUND((cumulative_count / prev_stage_count) * 100, 2)
        ELSE NULL
    END AS step_conversion_pct,
    CASE
        WHEN prev_stage_count IS NULL THEN 0
        ELSE GREATEST(0, prev_stage_count - cumulative_count)
    END AS drop_off_count,
    CASE
        WHEN prev_stage_count IS NULL THEN 0.00
        WHEN prev_stage_count > 0 THEN ROUND(((prev_stage_count - cumulative_count) / prev_stage_count) * 100, 2)
        ELSE NULL
    END AS drop_off_pct
FROM with_lag;

-- ----------------------------------------------------------------------------
-- 7. Data Quality & Pipeline Run Summary
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_dq_summary AS
SELECT
    r.run_id,
    r.started_at,
    r.finished_at,
    r.duration_sec,
    r.status AS run_status,
    r.rows_read,
    r.rows_valid,
    r.duplicates_removed,
    r.rows_quarantined,
    r.rows_loaded,
    CASE
        WHEN r.rows_read > 0
        THEN ROUND((r.rows_quarantined / r.rows_read) * 100, 2)
        ELSE NULL
    END AS quarantine_rate_pct,
    CASE
        WHEN r.rows_read > 0
        THEN ROUND((r.duplicates_removed / r.rows_read) * 100, 2)
        ELSE NULL
    END AS duplicate_rate_pct,
    dq.source_name,
    dq.severity,
    dq.issue_type,
    COUNT(dq.issue_id) AS issue_count
FROM etl_runs r
LEFT JOIN data_quality_issues dq ON r.run_id = dq.run_id
GROUP BY
    r.run_id,
    r.started_at,
    r.finished_at,
    r.duration_sec,
    r.status,
    r.rows_read,
    r.rows_valid,
    r.duplicates_removed,
    r.rows_quarantined,
    r.rows_loaded,
    dq.source_name,
    dq.severity,
    dq.issue_type;
