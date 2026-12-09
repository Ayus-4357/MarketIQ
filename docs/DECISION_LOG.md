# Decision Log — Marketing Pulse

Record of key architectural, technology, modeling, and scope decisions, including alternatives and trade-offs.

---

## DEC-001: Incremental Multi-Phase Delivery Model
- **Date:** 2026-12-08
- **Decision:** Build Marketing Pulse incrementally in small verified phases:
  1. Phase 0: Environment & continuity documentation
  2. Phase 1: MySQL relational schema & synthetic datasets
  3. Phase 2: Modular ETL pipeline (`ingest` -> `validate` -> `clean` -> `transform` -> `load`)
  4. Phase 3: SQL analytics & `pytest` verification
  5. Phase 4: FastAPI REST API
  6. Phase 5: React dashboard
  7. Phase 6 (Optional): Apache Airflow orchestration
- **Why Selected:** Prioritizes a working, interview-ready Data Engineering core (ETL + SQL + MySQL + Data Quality) before adding web serving or orchestration layers.
- **Alternatives Considered:** Building full-stack + Airflow all at once. Rejected due to debugging complexity and unverified Node.js/Airflow prerequisites.
- **Trade-offs:** UI and orchestration arrive later, but core data pipelines are tested and verifiable early.

---

## DEC-002: Retain Python 3.14.2 and Verify Dependency Compatibility Early
- **Date:** 2026-12-08
- **Decision:** Retain the locally installed `Python 3.14.2` inside a project-isolated `.venv`, and verify package compatibility before implementing each phase.
- **Verification (Phase 1 Dependencies):** Installed and imported native `cp314` / compatible wheels on 2026-12-08:
  - `pandas==3.1.2`
  - `mysql-connector-python==26.10.0`
  - `python-dotenv==1.2.4`
  - `pytest==9.2.0`
- **Alternatives Considered:** Downgrading to Python 3.11/3.12 immediately. Deferred unless a later-phase dependency (e.g., FastAPI/Pydantic or Airflow) fails compatibility checks.
- **Trade-offs:** Newer Python versions occasionally lag in third-party wheel support; pinning verified versions in `requirements.txt` and testing imports per phase mitigates surprises.

---

## DEC-003: MySQL Server 8.0 as Primary Relational Warehouse
- **Date:** 2026-12-08
- **Decision:** Use the already-installed local `MySQL Server 8.0.46` (`MySQL80` service on `127.0.0.1:3306`) connected via `mysql-connector-python` and `.env` configuration.
- **Why Selected:** Matches the target stack, reinforces SQL/DBMS strengths for Data Engineering interviews, and is already installed and running locally.
- **Alternatives Considered:** SQLite (zero-config fallback). Kept only as a fallback option if MySQL authentication/permissions block progress later.
- **Trade-offs:** Requires local `.env` credentials (excluded from Git via `.gitignore`) and parameterized SQL queries to prevent SQL injection.

---

## DEC-004: Pipeline Architecture & Idempotent Data Quality Design
- **Date:** 2026-12-08
- **Decision:** Structure the core pipeline as `Data Sources -> Ingestion -> Validation -> Cleaning -> Transformation -> MySQL -> SQL Analytics -> FastAPI -> React`.
- **Key Mechanisms:**
  - Separate operational audit tables (`etl_runs`, `data_quality_issues`) and quarantine files for invalid records instead of silently dropping bad rows.
  - Explicit duplicate detection (exact-row duplicates and business-key duplicates) before loading.
  - Idempotent loads (`UPSERT` / `ON DUPLICATE KEY UPDATE` or staged merge) so re-running a batch does not create duplicate facts.

---

## DEC-005: Account Engagement Scoring Must Use a Documented, Explainable Formula (No AI Claims)
- **Date:** 2026-12-08
- **Decision:** Account engagement ("Marketing Pulse Score") will use a transparent, deterministic, **rule-based weighted formula** documented in SQL/code and `README.md`. It must **never** be described or marketed as AI or machine learning.
- **Why Selected:** Explainability, reproducibility, auditability in SQL, and interview honesty. Every score component (e.g., weighted web event types, recency decay or window, active campaign touches, lead progression) can be traced directly back to source rows.
- **Trade-offs:** Heuristic weights are domain assumptions rather than statistically learned weights, so the exact weights and rationale will be explicitly documented in Phase 1/3.

---

## DEC-006: ROI Calculations Must Document Revenue Attribution Assumptions & Required Fields
- **Date:** 2026-12-08
- **Decision:** All ROI metrics (`(Attributed Revenue - Spend) / Spend`, plus edge-case handling when `Spend = 0`) must explicitly document:
  1. **Attribution model assumption** (e.g., last-touch vs. first-touch vs. equal multi-touch attribution across a lead/account's campaign touches, using a single clearly documented default model for MVP such as last-touch or direct `campaign_id` attribution on converted CRM leads).
  2. **Required source fields** (e.g., `campaign_id`, `spend` from campaign CSV; `lead_id`, `account_id`, `campaign_id`, `converted_flag` / `deal_stage`, `revenue_amount` from CRM leads; `conversion_date` / `event_timestamp` for time-window consistency).
  3. **Exclusion / edge-case rules** (e.g., how unattributed leads, zero-spend organic campaigns, and negative/null revenue or spend records are handled).
- **Why Selected:** Marketing ROI is meaningless in Data Engineering interviews unless attribution logic, grain mismatches (daily campaign spend vs. lead-level deal revenue), and denominator edge cases are explicitly defined.

---

## DEC-007: Defer React (Node.js) and Airflow to Later Phases
- **Date:** 2026-12-08
- **Decision:** Do not install or scaffold FastAPI, React, or Apache Airflow during Phase 0–3.
- **Why Selected:** Keeps focus on a verified working ETL + SQL core first, avoids premature complexity, and respects verified environment constraints (`Node.js` unconfirmed on disk; `Apache Airflow` requires WSL2 or Docker on Windows).

---

## DEC-008: Phase 0.5 Frontend-Contract-First Strategy & Dark-Theme SaaS Spec
- **Date:** 2026-12-08
- **Decision:** Insert **Phase 0.5 (Frontend Planning & Dashboard Design)** prior to Phase 1, documented in `docs/FRONTEND_DESIGN_SPEC.md`. Build sequence remains: Frontend Design Spec (Phase 0.5) → MySQL Schema & Synthetic Data (Phase 1) → ETL Pipeline (Phase 2) → SQL Analytics & Pytest (Phase 3) → FastAPI Backend (Phase 4) → React Dashboard connected to live API endpoints (Phase 5).
- **UI & Stack Choices (Planned for Phase 5):**
  - Enterprise dark-theme design system (`#0B0F19` / `#111827` surfaces, Indigo `#6366F1` primary accent, Emerald/Amber/Rose semantic tokens, `Inter` + tabular/monospace numeric typography).
  - Eight dedicated views: Overview Dashboard, Campaign Analytics, Account Intelligence, Lead Analytics, Channel Performance, Funnel Analysis, Data Pipeline Monitoring, and Data Quality Reports.
  - Minimal planned frontend dependencies: React + Vite + React Router + Tailwind CSS + `recharts` + `lucide-react`.
- **Why Selected:** Defining dashboard metrics, filters, and API data contracts upfront ensures the MySQL schema (`Phase 1`), ETL outputs (`Phase 2`), and SQL views (`Phase 3`) directly serve every UI requirement without rework—while strictly forbidding fake/hardcoded metrics as real functionality.

---

## DEC-009: Phase 0.6 Visual Prototype Architecture (Decoupled Service + Custom CSS Tokens)
- **Date:** 2026-12-08
- **Decision:** Implement the Phase 0.6 visual prototype in `frontend/` using **React 18.3.1 + Vite 6.4.6 + React Router 7 + Recharts 2.15 + Lucide React**, styled with clean CSS custom properties (`src/styles/tokens.css`, `src/styles/dashboard.css`) instead of adding Tailwind/PostCSS or heavyweight UI libraries.
- **Data Isolation Rule:** All synthetic demo datasets live in `src/data/demoData.js` and are accessed exclusively through `src/services/analyticsService.js` (never imported directly by pages). All pages carry a visible `DEMO DATA` indicator.
- **Why Selected:** Minimizes frontend build dependencies, avoids peer/build complexity, and keeps the UI completely decoupled from the future FastAPI backend so Phase 5 integration only updates `analyticsService.js`.

---

## DEC-010: Phase 1 Star-Schema & Audit Table Design (`sql/schema.sql`)
- **Date:** 2026-12-08
- **Decision:** Model `marketing_pulse` in MySQL `8.0.46` (`InnoDB`, `utf8mb4_unicode_ci`) with 7 tables:
  - **Audit:** `etl_runs` (`run_id` PK), `data_quality_issues` (`issue_id` PK, `fk_dq_run`)
  - **Dimensions:** `dim_campaigns` (`campaign_id` PK), `dim_accounts` (`account_id` PK)
  - **Facts:** `fact_campaign_performance` (`uq_campaign_metric_date (campaign_id, metric_date)`), `fact_web_events` (`event_id` PK, nullable `campaign_id`), `fact_leads` (`lead_id` PK, nullable `campaign_id`)
- **Key Modeling Choices:**
  - Nullable `campaign_id` on `fact_web_events` and `fact_leads` preserves organic web traffic and unattributed CRM leads without forcing synthetic placeholder campaigns (aligns with `DEC-006`).
  - Unique/primary business keys (`campaign_id`, `account_id`, `(campaign_id, metric_date)`, `event_id`, `lead_id`) enable idempotent `ON DUPLICATE KEY UPDATE` loads in Phase 2.
  - Database-level `CHECK` constraints enforce `budget >= 0`, `end_date >= start_date`, `impressions >= 0`, `clicks >= 0 AND clicks <= impressions`, `spend >= 0`, `revenue_amount >= 0`, and `converted_date >= created_date` as a second line of defense behind Python validation.
  - Sample CSVs (`campaigns.csv`, `web_events.csv`, `crm_leads.csv`) use synthetic B2B identifiers only (no personal email/phone PII) and intentionally seed dirty records for Phase 2 validation/quarantine testing.

---

## DEC-011: Phase 2 ETL Processing Order (`Normalize -> Validate -> Deduplicate -> Transform -> Upsert`)
- **Date:** 2026-12-08
- **Decision:** Execute per-source ETL stages in the order **Normalize Strings -> Validate Rows (incl. Cross-Source FK Checks) -> Deduplicate Valid Business Keys -> Transform (`NaN/NaT -> None`) -> Idempotent MySQL Upsert**.
- **Why Selected:**
  - Normalizing whitespace/casing before validation ensures recoverable formatting differences (e.g., `" linkedin ads "`, `" mql "`) are rescued rather than wrongly quarantined.
  - Validating before deduplication prevents invalid rows with blank keys from collapsing together and ensures an invalid later row does not overwrite a valid earlier row on the same key.
  - Processing `campaigns.csv` first establishes `valid_campaign_ids` so orphan `campaign_id` references (e.g., `CMP-999`) in `web_events.csv` and `crm_leads.csv` are caught and quarantined as `orphan_fk` before hitting MySQL FK errors.
  - Logging `WARNING` (`duplicate_record`) alongside `ERROR` rows into `data_quality_issues` and CSV quarantine files provides full pipeline observability.

---

## DEC-012: Phase 3 SQL Analytics Modeling Rules (`sql/analytics.sql`)
- **Date:** 2026-12-08
- **Decision:** Implement 7 reusable MySQL `8.0` views (`vw_campaign_metrics`, `vw_account_pulse`, `vw_channel_summary`, `vw_lead_analytics`, `vw_lead_attribution_split`, `vw_funnel_stages`, `vw_dq_summary`) with these strict rules:
  1. **Zero Cartesian Fan-Out:** Pre-aggregate `fact_campaign_performance`, `fact_web_events`, and `fact_leads` in CTEs at the target key grain before joining to dimension tables.
  2. **Channel ROI from Totals Only:** `vw_channel_summary` computes `roi_pct = ((SUM(attributed_revenue) - SUM(total_spend)) / SUM(total_spend)) * 100` (returning `NULL` when `total_spend = 0`). Never averages campaign-level ROI percentages.
  3. **Account Pulse Score Formula Preserved:** `vw_account_pulse` implements the exact deterministic rule-based formula from `docs/FRONTEND_DESIGN_SPEC.md` (`high_intent_events * 15 + standard_events * 4 + distinct_campaign_touches * 6 + stage_points`, with `High >= 75`, `Medium 40–74`, `Low < 40`) — strictly rule-based, never AI.
  4. **Unattributed Leads Separated:** `vw_campaign_metrics` includes only `campaign_id IS NOT NULL`, while `vw_lead_analytics` and `vw_lead_attribution_split` expose `Campaign-Attributed` (`$183,400.00`) vs. `Unattributed` (`$16,500.00`) reconciling to total CRM revenue (`$199,900.00`).
  5. **Cumulative Snapshot Funnel Excluding Disqualified:** Because `fact_leads` stores current `lead_stage` snapshots without stage-transition history, `vw_funnel_stages` computes cumulative progression over non-disqualified leads (`14 -> 13 -> 11 -> 9 -> 7`) and reports disqualified leads (`1`) separately via `disqualified_at_stage` and `disqualified_leads_total`.

---

## DEC-013: Phase 4 Read-Only FastAPI Layer & Contract Alignment (`src/marketing_pulse/api/`)
- **Date:** 2026-12-08
- **Decision:** Build a modular read-only (`GET`-only) FastAPI backend (`schemas.py`, `queries.py`, `routes.py`, `main.py`) matching the exact JSON response field names expected by `frontend/src/services/analyticsService.js`.
- **Key Implementation Choices:**
  - Use Phase 3 MySQL views (`vw_campaign_metrics`, `vw_account_pulse`, `vw_channel_summary`, `vw_lead_analytics`, `vw_lead_attribution_split`, `vw_funnel_stages`, `vw_dq_summary`) directly for default queries, and parameterized `%s` SQL subqueries when date-window or objective/channel filters require dynamic slicing.
  - Validate query parameters strictly via Pydantic/FastAPI (`422` on invalid enums, out-of-range pagination, or `start_date > end_date`).
  - Catch database errors safely (`503 {"detail": "Database service unavailable."}`) without leaking credentials, SQL statements, or stack traces.
  - Configure CORS explicitly for `http://127.0.0.1:5173` and `http://localhost:5173` (`GET` methods only).

---

## DEC-014: Phase 5 Live Frontend Integration & Shared Health/Filter State
- **Date:** 2026-12-08
- **Decision:** Connect `frontend/` to FastAPI (`VITE_API_BASE_URL`, default `http://127.0.0.1:8000`) via `analyticsService.js`, a shared `useApiQuery` hook, `ApiStateNotice`, and shared `Layout.jsx` context for `/api/v1/health` and `/api/v1/filters`.
- **Key Integration Rules:**
  - Zero fallback to `demoData.js` on API errors (show `API OFFLINE` and `Retry` explicitly).
  - Default Global Date Range to `"all"` (`All Loaded Data`) and pass `start_date`/`end_date` only to endpoints that support them (`/overview`, `/campaigns`, `/leads`), showing a clear scope note on `/accounts`, `/channels`, and `/funnel` when a date window is selected.
  - Wire real `serverPagination` (`page`, `page_size`) on `LeadsPage` and `DataQualityPage`, resetting `page` to `1` whenever filters change.
  - Retain `SYNTHETIC SAMPLE DATA` labeling alongside `API CONNECTED` / `API OFFLINE` so synthetic CSV origins remain transparent even over live MySQL + FastAPI.

---

## DEC-015: Authentication Architecture (`HttpOnly` JWT Cookies, Argon2id, Rate Limiting, Repeatable Migration)
- **Date:** 2026-12-08
- **Decision:** Implement full-stack authentication using **Argon2id** (`argon2-cffi`), **HS256 JWTs** (`PyJWT`) stored in **`HttpOnly`, `SameSite=Lax` cookies** (with configurable `COOKIE_SECURE` flag for production HTTPS), per-(IP, email) + IP **sliding-window login throttling** (`429`), **`jti` revocation** (`revoked_tokens`), **`token_version` global invalidation** on password rotation, and **single-use SHA-256 hashed reset tokens** sent over real SMTP (`503` if unconfigured).
- **Key Trade-offs & Hardening Notes:**
  - `HttpOnly` cookies protect JWTs from JavaScript XSS access compared to `localStorage`; `get_current_user` also supports `Authorization: Bearer` fallback when no cookie is present for CLI/Swagger API testing, and `COOKIE_SECURE` defaults to `false` for local HTTP (`127.0.0.1`) and must be set to `true` under HTTPS in production.
  - Public `/auth/signup` ignores any client-supplied role and enforces `role = 'analyst'`.
  - Database schema additions live in repeatable `sql/migrations/001_add_auth_tables.sql` (and mirrored in `sql/schema.sql`), preserving all 7 existing tables, row counts, constraints, and 7 SQL views.
  - All 9 analytics/filter routes require `Depends(get_current_user)` (`401` unauthenticated); `/api/v1/health` remains public with readiness/ETL metadata only.

---

## DEC-016: Theme Persistence (`mp_theme`), Recharts Hook, and Sticky Campaign Search
- **Date:** 2026-12-08
- **Decision:** Keep dark theme as default, apply saved `localStorage` (`mp_theme`) in `frontend/index.html` before React mounts (preventing FOUC), manage theme toggling in `ThemeContext.jsx`, replace static `CHART_*` constants with `useChartTheme()`, and keep the existing campaign search inside `CampaignsPage.jsx`'s sticky `.sticky-filter-bar` rather than inventing a duplicate global search input.
- **Key Implementation Choices:**
  - `Topbar.jsx` reads authenticated identity (`full_name`, `email`, `role`) exclusively from `AuthContext` (`/api/v1/auth/me`) and provides `My Profile` (`/profile`), `Change Password` (`/profile#change-password`), and `Logout` in an accessible dropdown closing on outside click, Escape, or navigation.
  - Replaced document-level sticky topbar positioning with a dedicated `.page-content` vertical scroll container (`flex: 1; min-height: 0; overflow-y: auto; z-index: 1`) beneath a non-scrolling `.topbar` (`flex-shrink: 0; z-index: 30`) inside a `100dvh` `.app-shell`, keeping `.sidebar` (`z-index: 40`) and `.sidebar-backdrop` (`z-index: 35`) above `.topbar`, preserving `.auth-shell` body scrolling on auth routes, and making `.filter-bar` uniformly sticky (`top: 0; z-index: 20` inside `.page-content`) across all 8 dashboard pages (reverting to `position: static` below `767px` width or `540px` height), while keeping KPI cards, info banners, charts, and tables non-sticky.

---

## DEC-017: Option 5 Enterprise Executive Command Center Redesign (Stages 1–2)
- **Date:** 2026-12-09
- **Decision:** Align the frontend visually to the approved **Option 5** reference (`#06131D` deep navy, `#0D9488 -> #14B8A6` teal/turquoise, `#D9B45A / #E2C16B` muted gold in dark mode; `#F5F4EE` warm off-white, `#FFFFFF` cards, `#0F766E` forest teal, `#B08328` antique gold in light mode) using frontend-only changes backed strictly by unmodified FastAPI endpoints.
- **Key Implementation Choices:**
  - **No Fake Maps / Regional Fabrication:** Adapted the Option 5 regional breakdown panel (`RegionalInsightsPanel`) to aggregate real `region` rows (`North America`, `EMEA`, `APAC`) returned by `GET /api/v1/accounts/intelligence` instead of inventing an India map or synthetic state percentages.
  - **Real Trapezoid Funnel & Zero-Spend ROI Safety:** `FunnelTrapezoidPanel` renders SVG polygons proportional to cumulative active stages from `GET /api/v1/funnel` while displaying `Disqualified` lead counts separately; `TopCampaignRoiPanel` handles `Spend = $0` / `roi_pct = null` cleanly as `N/A`.
  - **Preserving All 6 Overview Metrics:** Placed the 4 core executive metrics in the primary Option 5 horizontal KPI row and surfaced `Avg Account Pulse Score (Rule-Based, Not AI)`, `Unattributed CRM Revenue`, and `Latest ETL Run` in a compact telemetry strip immediately beneath so zero backend metrics are dropped.
