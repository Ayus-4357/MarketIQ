# Frontend Design Specification — Marketing Pulse (Phase 0.5)

**Status:** Draft Design Specification (Pending Approval — No React code implemented yet)
**Target Product:** Marketing Pulse — B2B Marketing Data Engineering & Analytics Platform
**Development Strategy:** Design Frontend Specification (Phase 0.5) → MySQL Schema & Synthetic Data (Phase 1) → ETL Pipeline (Phase 2) → SQL Analytics & Pytest (Phase 3) → FastAPI Backend (Phase 4) → React Dashboard Connected to Real API Data (Phase 5) → Optional Airflow Check (Phase 6).

---

## 1. Core Design Principles

1. **Data Truthfulness (No Fake Metrics):** Every KPI card, chart, and table binds strictly to real FastAPI endpoints backed by MySQL tables/views. Loading, empty-state, and API-error states must be shown explicitly—never substitute hardcoded numbers as live data.
2. **Explainability by Design:**
   - **Account Engagement ("Pulse Score"):** Displays the exact deterministic, rule-based formula breakdown (no AI/ML claims).
   - **Campaign & Channel ROI:** Displays revenue attribution rules (`direct campaign_id / last-touch` on converted CRM leads) and edge-case rules (`spend = 0` → `N/A`) directly alongside ROI views.
3. **Data Engineering Visibility:** Treats **Data Pipeline Monitoring** and **Data Quality Reports** as first-class views alongside marketing analytics, demonstrating end-to-end observability.
4. **Minimal Frontend Dependencies (Planned for Phase 5):**
   - **Core:** React + Vite + TypeScript (or modern JS) + React Router
   - **Styling:** Tailwind CSS (utility-first dark theme tokens)
   - **Charts:** `recharts` (lightweight, declarative React charts)
   - **Icons:** `lucide-react`
   - *Avoid heavy component libraries (e.g., MUI, Ant Design, Redux) unless a concrete need arises.*

---

## 2. Enterprise SaaS Dark Theme Design System

### 2.1 Color Tokens
| Token Role | Hex | Usage |
| :--- | :--- | :--- |
| **App Background** | `#0B0F19` | Root canvas |
| **Surface / Card** | `#111827` | KPI cards, chart containers, data tables |
| **Elevated Surface / Hover** | `#1A2332` | Table row hover, dropdowns, active sidebar item |
| **Border / Divider** | `#1F2937` | `1px` crisp structural borders |
| **Text Primary** | `#F8FAFC` | Headings, primary KPI values |
| **Text Secondary** | `#94A3B8` | Labels, table headers, subtitles |
| **Text Muted** | `#64748B` | Captions, axis ticks, timestamps |
| **Primary Accent (Indigo)** | `#6366F1` | Active nav, primary CTA, primary series |
| **Secondary Accent (Cyan)** | `#06B6D4` | Secondary chart series, web event metrics |
| **Success / Positive** | `#10B981` | Positive ROI, pipeline `SUCCESS`, conversion gains |
| **Warning / Attention** | `#F59E0B` | Quarantined rows, duplicate warnings, medium tier |
| **Danger / Negative** | `#F43F5E` | Negative ROI, pipeline `FAILED`, funnel drop-off |

### 2.2 Typography & Data Formatting
- **UI Font:** `Inter`, system-ui, sans-serif
- **Numeric / Technical Font:** `JetBrains Mono` (or `font-variant-numeric: tabular-nums`) for KPI values, currency, percentages, `run_id`, and SQL/record identifiers so columns align vertically.
- **Formatting Rules:**
  - Currency: `$12,450` / `$1.24M` with full exact figure in tooltip
  - Percentages: `1 decimal place` (`14.8%`)
  - Ratios / Zero-Denominator Safety: When `spend = 0`, display `N/A` (never `Infinity` or fake `0%` without context)

### 2.3 Layout & Navigation Shell
- **Left Sidebar (`240px` fixed on desktop, collapsible drawer on tablet/mobile):**
  - **Brand Header:** `Marketing Pulse` + environment badge (`B2B Analytics`)
  - **Group 1 — Executive**
    - `Overview Dashboard` (`/`)
  - **Group 2 — Marketing Analytics**
    - `Campaign Analytics` (`/campaigns`)
    - `Account Intelligence` (`/accounts`)
    - `Lead Analytics` (`/leads`)
    - `Channel Performance` (`/channels`)
    - `Funnel Analysis` (`/funnel`)
  - **Group 3 — Data Engineering & Quality**
    - `Data Pipeline Monitoring` (`/pipeline`)
    - `Data Quality Reports` (`/data-quality`)
- **Top Bar (`64px` sticky):**
  - Current Page Title & breadcrumb
  - Global **Date Range** picker (applies on analytics pages)
  - **Data Freshness Pill:** Displays last `etl_runs.finished_at` and run status (`SUCCESS` / `PARTIAL` / `FAILED`) fetched from the pipeline summary endpoint
- **Responsive Grid:**
  - Desktop (`>=1280px`): 4-column KPI row, 12-column chart/table grid
  - Tablet (`768px–1279px`): 2-column KPI row, stacked full-width charts
  - Mobile (`<768px`): 1-column stack, horizontally scrollable tables

---

## 3. Page-by-Page Component & Backend Data Specification

### Page 1: Overview Dashboard (`/`)
**Purpose:** Executive summary combining marketing performance, engagement health, and pipeline freshness.
- **Filters:** `date_range` (`start_date`, `end_date`), `channel`, `region`.
- **KPI Cards (6):**
  1. `Total Ad Spend` (`SUM(spend)`)
  2. `Attributed Revenue` (`SUM(revenue_amount)` on converted leads)
  3. `Blended ROI %` (`(Attributed Revenue - Total Spend) / Total Spend * 100`, `N/A` if `Spend = 0`)
  4. `Total Leads & Conversion Rate %` (`COUNT(leads)`, `converted / total * 100`)
  5. `Avg Account Pulse Score` (`AVG(pulse_score)`)
  6. `Latest ETL Run Status` (status + rows loaded from latest `etl_runs`)
- **Charts (2):**
  1. **Spend vs. Attributed Revenue Over Time** (Dual-line or area/bar combo chart grouped by day/week)
  2. **ROI % by Marketing Channel** (Horizontal bar chart with zero-line reference)
- **Tables (2 compact summary tables):**
  1. **Top 5 Campaigns by Attributed Revenue** (`campaign_name`, `channel`, `spend`, `attributed_revenue`, `roi_pct`)
  2. **Top 5 Engaged Accounts** (`account_name`, `industry`, `pulse_score`, `engagement_tier`, `converted_leads`)
- **Planned API Endpoint:** `GET /api/v1/overview?start_date=&end_date=&channel=&region=`

---

### Page 2: Campaign Analytics (`/campaigns`)
**Purpose:** Evaluate individual campaign effectiveness, spend efficiency, and ROI.
- **Filters:** `date_range`, `channel`, `status` (`active`, `paused`, `completed`), `search` (campaign name/ID).
- **KPI Cards (4):**
  1. `Active / Total Campaigns`
  2. `Total Campaign Spend`
  3. `Blended CTR %` (`SUM(clicks) / SUM(impressions) * 100`) & `Avg CPC` (`SUM(spend) / SUM(clicks)`)
  4. `Campaign Attributed Revenue & ROI %`
- **Charts (2):**
  1. **Campaign Spend vs. Attributed Revenue** (Grouped bar chart for top 10 campaigns)
  2. **Daily Campaign Impressions, Clicks & Spend Trend** (Multi-series trend chart)
- **Table (1):**
  - **Campaign Performance Table** (server/API-backed sortable columns): `campaign_id`, `campaign_name`, `channel`, `status`, `impressions`, `clicks`, `ctr_pct`, `spend`, `cpc`, `leads_count`, `conversions_count`, `attributed_revenue`, `roi_pct`.
  - Includes an inline **Attribution Info Banner** stating the ROI formula and direct/last-touch attribution assumption.
- **Planned API Endpoint:** `GET /api/v1/campaigns?start_date=&end_date=&channel=&status=&search=`

---

### Page 3: Account Intelligence (`/accounts`)
**Purpose:** Track B2B account engagement using a transparent, explainable rule-based **Pulse Score**.
- **Filters:** `date_range`, `industry`, `company_size`, `region`, `engagement_tier` (`High`, `Medium`, `Low`).
- **KPI Cards (4):**
  1. `Tracked Accounts`
  2. `High-Engagement Accounts` (count & % of total)
  3. `Average Pulse Score`
  4. `Engaged Accounts with Converted Leads`
- **Charts (2):**
  1. **Account Distribution by Engagement Tier** (Donut / bar chart: `High`, `Medium`, `Low`)
  2. **Top 10 Accounts by Pulse Score** (Horizontal bar chart showing score composition: web events vs. campaign touches vs. lead progression)
- **Table & Methodology Panel:**
  - **Explainable Scoring Formula Card (Required):** Clearly states the deterministic rule-based weights (to be finalized in Phase 1/3), e.g., weighted sum of website event types + campaign interactions + lead stage progression — explicitly labeled **Rule-Based Deterministic Score (Not AI)**.
  - **Account Intelligence Table:** `account_id`, `account_name`, `industry`, `company_size`, `region`, `web_events_count`, `high_intent_events`, `lead_count`, `highest_lead_stage`, `pulse_score`, `engagement_tier`, `last_activity_at`.
- **Planned API Endpoint:** `GET /api/v1/accounts/intelligence?start_date=&end_date=&industry=&company_size=&region=&tier=`

---

### Page 4: Lead Analytics (`/leads`)
**Purpose:** Monitor CRM lead volume, stage distribution, conversion velocity, and deal revenue.
- **Filters:** `date_range`, `channel`, `campaign_id`, `lead_stage`, `lead_status`.
- **KPI Cards (4):**
  1. `Total Validated Leads`
  2. `Qualified Leads (MQL + SQL)`
  3. `Lead Conversion Rate %` (`converted_leads / total_leads * 100`)
  4. `Total & Average Attributed Deal Value`
- **Charts (2):**
  1. **Lead Volume by Funnel Stage** (Bar chart)
  2. **Weekly Leads Created vs. Converted** (Dual-line trend chart)
- **Table (1):**
  - **CRM Lead Records Table** (paginated): `lead_id`, `account_name`, `campaign_name`, `channel`, `lead_stage`, `lead_status`, `is_converted`, `revenue_amount`, `created_date`, `converted_date`.
  - *Privacy Note:* Displays synthetic IDs/account names only; avoids raw personal email/phone exposure.
- **Planned API Endpoint:** `GET /api/v1/leads?start_date=&end_date=&channel=&campaign_id=&stage=&status=&page=&page_size=`

---

### Page 5: Channel Performance (`/channels`)
**Purpose:** Compare acquisition channels (e.g., LinkedIn Ads, Google Search, Email, Organic/Webinar) on cost, volume, and ROI.
- **Filters:** `date_range`, `channel`, `objective`.
- **KPI Cards (4):**
  1. `Top ROI Channel`
  2. `Most Efficient CPL Channel` (Lowest Cost Per Lead)
  3. `Total Active Channels`
  4. `Blended Cost Per Lead (CPL)` (`SUM(spend) / COUNT(leads)`)
- **Charts (2):**
  1. **Spend vs. Attributed Revenue by Channel** (Grouped bar chart)
  2. **Channel Efficiency Comparison** (Bar chart comparing `CTR %`, `Conversion Rate %`, or `CPL` across channels)
- **Table (1):**
  - **Channel Benchmark Matrix:** `channel`, `campaigns_count`, `total_spend`, `impressions`, `clicks`, `ctr_pct`, `leads_count`, `cpl`, `conversions_count`, `conversion_rate_pct`, `attributed_revenue`, `roi_pct`.
- **Planned API Endpoint:** `GET /api/v1/channels?start_date=&end_date=&channel=&objective=`

---

### Page 6: Funnel Analysis (`/funnel`)
**Purpose:** Identify conversion bottlenecks and stage-by-stage drop-off rates across the B2B journey.
- **Filters:** `date_range`, `channel`, `campaign_id`, `region`.
- **KPI Cards (4):**
  1. `Top-of-Funnel Leads` (or Impressions/Clicks summary)
  2. `MQL → SQL Conversion %`
  3. `Overall Lead → Closed-Won %`
  4. `Highest Drop-Off Stage` (stage name + drop-off %)
- **Charts (2):**
  1. **B2B Funnel Visualization** (Sequential horizontal funnel bars: e.g., `Lead` → `MQL` → `SQL` → `Opportunity` → `Closed-Won`, paired with top-of-funnel `Impressions` & `Clicks` context card)
  2. **Stage-to-Stage Drop-Off Rate %** (Bar chart highlighting where drop-off is highest)
- **Table (1):**
  - **Funnel Stage Breakdown Table:** `stage_order`, `stage_name`, `lead_count`, `pct_of_top_of_funnel`, `step_conversion_pct`, `drop_off_count`, `drop_off_pct`.
- **Planned API Endpoint:** `GET /api/v1/funnel?start_date=&end_date=&channel=&campaign_id=&region=`

---

### Page 7: Data Pipeline Monitoring (`/pipeline`)
**Purpose:** Provide Data Engineering operational visibility into ETL execution history, throughput, and errors.
- **Filters:** `status` (`SUCCESS`, `PARTIAL_SUCCESS`, `FAILED`), `date_range`.
- **KPI Cards (4):**
  1. `Total Pipeline Runs`
  2. `Run Success Rate %`
  3. `Last Run Rows Loaded / Quarantined`
  4. `Average Execution Duration (sec)`
- **Charts (2):**
  1. **Rows Processed per Run** (Stacked bar chart: `rows_loaded`, `duplicates_removed`, `rows_quarantined`)
  2. **Pipeline Execution Duration Trend** (Line chart across recent `run_id`s)
- **Table (1):**
  - **ETL Run History Log:** `run_id`, `started_at`, `finished_at`, `duration_sec`, `status`, `source_files`, `rows_read`, `rows_valid`, `duplicates_removed`, `rows_quarantined`, `rows_loaded`, `error_message`.
- **Planned API Endpoint:** `GET /api/v1/pipeline/runs?status=&start_date=&end_date=`

---

### Page 8: Data Quality Reports (`/data-quality`)
**Purpose:** Surface validation failures, duplicate records caught, and quarantined rows with actionable root-cause details.
- **Filters:** `source_name` (`campaigns`, `web_events`, `crm_leads`), `issue_type` (`missing_required`, `invalid_type`, `negative_value`, `duplicate_record`, `orphan_fk`, `invalid_date`), `severity` (`ERROR`, `WARNING`), `run_id`, `date_range`.
- **KPI Cards (4):**
  1. `Total Quality Issues Logged`
  2. `Overall Quarantine Rate %` (`rows_quarantined / rows_read * 100`)
  3. `Duplicate Records Handled`
  4. `Highest-Issue Source` (`source_name` + issue count)
- **Charts (2):**
  1. **Issues by Type & Source** (Stacked bar chart)
  2. **Quarantine Rate % Over ETL Runs** (Line chart)
- **Table (1):**
  - **Data Quality Issue & Quarantine Ledger:** `issue_id`, `run_id`, `source_name`, `issue_type`, `severity`, `field_name`, `record_identifier`, `issue_detail`, `detected_at`.
- **Planned API Endpoint:** `GET /api/v1/data-quality/issues?source_name=&issue_type=&severity=&run_id=&start_date=&end_date=`

---

## 4. Backend Data & SQL Metrics Mapping

Every dashboard page maps directly to planned MySQL tables (Phase 1) and SQL analytical views/queries (Phase 3):

| Planned MySQL Table / SQL View | Type | Supports Dashboard Pages | Core Metrics / Columns Provided |
| :--- | :--- | :--- | :--- |
| `dim_campaigns` | Dimension Table | Overview, Campaigns, Channels, Funnel | `campaign_id`, `campaign_name`, `channel`, `objective`, `status`, `budget`, `start_date`, `end_date` |
| `dim_accounts` | Dimension Table | Overview, Account Intelligence, Leads | `account_id`, `account_name`, `industry`, `company_size`, `region` |
| `fact_campaign_performance` | Fact Table | Overview, Campaigns, Channels, Funnel | Daily `impressions`, `clicks`, `spend` per `campaign_id` |
| `fact_web_events` | Fact Table | Account Intelligence, Funnel | `event_id`, `account_id`, `campaign_id`, `event_type`, `event_timestamp` |
| `fact_leads` | Fact Table | Overview, Campaigns, Accounts, Leads, Channels, Funnel | `lead_id`, `account_id`, `campaign_id`, `lead_stage`, `lead_status`, `is_converted`, `revenue_amount`, `created_date`, `converted_date` |
| `etl_runs` | Audit Table | Overview (Freshness Pill), Pipeline Monitoring | `run_id`, `started_at`, `finished_at`, `status`, `rows_read`, `rows_valid`, `duplicates_removed`, `rows_quarantined`, `rows_loaded`, `error_message` |
| `data_quality_issues` | Audit Table | Data Quality Reports | `issue_id`, `run_id`, `source_name`, `record_identifier`, `issue_type`, `severity`, `field_name`, `issue_detail`, `detected_at` |
| `vw_campaign_metrics` *(planned)* | SQL View | Overview, Campaigns | Joins `dim_campaigns`, aggregated `fact_campaign_performance`, and attributed `fact_leads` to compute `CTR`, `CPC`, `CPL`, `conversions`, `attributed_revenue`, `roi_pct` |
| `vw_channel_summary` *(planned)* | SQL View | Overview, Channels | Channel-level aggregation of spend, impressions, clicks, leads, CPL, conversions, revenue, ROI |
| `vw_account_pulse` *(planned)* | SQL View | Overview, Account Intelligence | Deterministic rule-based engagement score (`pulse_score`), component counts, and `engagement_tier` per account |
| `vw_funnel_stages` *(planned)* | SQL View | Funnel Analysis, Leads | Ordered lead stage counts, step conversion %, and stage drop-off % |
| `vw_dq_summary` *(planned)* | SQL View | Data Quality Reports, Pipeline Monitoring | Issue counts grouped by `run_id`, `source_name`, `issue_type`, `severity`, plus quarantine rate % |

---

## 5. Metric Assumptions & Edge-Case Rules (Required by DEC-005 & DEC-006)

1. **ROI Attribution Assumption (to lock in Phase 1/3):**
   - **Required source fields:** `fact_campaign_performance.campaign_id`, `fact_campaign_performance.spend`, `fact_leads.campaign_id`, `fact_leads.is_converted`, `fact_leads.revenue_amount`.
   - **Default MVP Model:** Direct `campaign_id` / last-touch attribution on converted CRM leads (`is_converted = TRUE`). Unattributed leads (`campaign_id IS NULL`) are tracked separately and excluded from campaign-specific ROI denominators.
   - **Edge cases:** `spend = 0` → `roi_pct = NULL` (rendered as `N/A`); negative spend/revenue records are quarantined during validation rather than distorting ROI.
2. **Account Engagement Formula Assumption (to lock in Phase 1/3):**
   - Weighted rule-based score combining normalized website event points (e.g., pricing/demo page views weighted higher than general blog visits), campaign touches, and lead stage progression. Exact point weights and tier thresholds (`Low`, `Medium`, `High`) will be codified in `sql/analytics.sql` and exposed transparently in the UI.
