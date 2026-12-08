# MarketIQ

**B2B Marketing Intelligence & Analytics Platform**

MarketIQ is an end-to-end B2B marketing data engineering, SQL analytics, REST API, and interactive dashboard platform. It ingests multi-source synthetic marketing datasets (campaign performance, web engagement events, and CRM leads), enforces validation and quarantine auditing in Python/Pandas, models dimensions, facts, and analytical views in **MySQL 8.0**, exposes authenticated endpoints via **FastAPI**, and renders an interactive **React + Vite** analytics workspace with dark and light themes.

> **Repository Naming Note:** MarketIQ preserves original internal package and database identifiers (`src/marketing_pulse/` and MySQL database `marketing_pulse`) for stability across scripts, SQL views, and tests.

---

## Table of Contents

1. [Problem Statement & Objectives](#problem-statement--objectives)
2. [Key Features](#key-features)
3. [Technology Stack](#technology-stack)
4. [Architecture](#architecture)
5. [ETL Pipeline](#etl-pipeline)
6. [Database Schema & Seven Analytics Views](#database-schema--seven-analytics-views)
7. [Authentication & Security](#authentication--security)
8. [Eight Dashboard Pages](#eight-dashboard-pages)
9. [Screenshots](#screenshots)
10. [Project Structure](#project-structure)
11. [Installation & Local Setup](#installation--local-setup)
12. [Environment Configuration (`.env.example`)](#environment-configuration-envexample)
13. [Running ETL, Backend & Frontend](#running-etl-backend--frontend)
14. [Executing Tests](#executing-tests)
15. [Synthetic Dataset Limitations & Assumptions](#synthetic-dataset-limitations--assumptions)
16. [Future Improvements](#future-improvements)

---

## Problem Statement & Objectives

B2B marketing teams frequently struggle with fragmented data across ad platforms, website telemetry, and CRM systems:
- **Dirty multi-source inputs:** Duplicate records, missing required fields, malformed values, and broken cross-system `campaign_id` references distort reporting when loaded without validation.
- **Misleading attribution & ROI math:** Blending unattributed pipeline revenue into campaign ROI or averaging campaign-level ROI percentages produces inaccurate channel benchmarks and divide-by-zero errors on zero-spend campaigns.
- **Opaque engagement scoring:** Many tools label black-box scores as "AI" without auditable inputs.

**MarketIQ Objectives:**
1. Build an idempotent, auditable Python/Pandas ETL pipeline that separates valid loads from quarantined rows and tracks every batch run in MySQL.
2. Compute all core analytics in transparent MySQL 8.0 views—eliminating fan-out, isolating unattributed leads, handling zero spend as SQL `NULL`, and using a deterministic rule-based engagement formula.
3. Serve analytics safely behind an authenticated, parameterized, read-only FastAPI layer and a responsive dark/light React dashboard.

---

## Key Features

- **Idempotent Multi-Source ETL (`run_etl.py`):** Ingests `campaigns.csv`, `web_events.csv`, and `crm_leads.csv`, strips whitespace/normalizes casing, deduplicates deterministically (`WARNING`), quarantines invalid/orphaned rows (`ERROR`) to CSV (`data/quarantine/`), and upserts cleanly into MySQL via `ON DUPLICATE KEY UPDATE`.
- **Seven Verified MySQL 8.0 Analytical Views (`sql/analytics.sql`):** Pre-aggregated campaign metrics, explainable rule-based Account Pulse Scores, channel-level ROI computed from channel totals, lead attribution reconciliation, cumulative snapshot funnel analysis, and data-quality reporting.
- **Authenticated FastAPI REST API (`run_api.py`):** Strictly parameterized `%s` SQL queries, Pydantic schema validation (`422`), safe error handling (`503` without exposing SQL/credentials), configurable CORS, and Swagger/OpenAPI docs at `/docs`.
- **Production-Minded Session Security:** Argon2id password hashing, HS256 JWTs stored in `HttpOnly`, `SameSite=Lax` cookies (`mp_access_token`), sliding-window login rate limiting (`429`), token revocation (`jti` + `token_version`), analyst-only public signup, and single-use SHA-256 reset tokens over SMTP.
- **Eight Interactive React Dashboard Pages (`frontend/`):** Custom `MarketIQLogo` SVG brand identity, dark/light themes persisted via `mp_theme` in `localStorage`, sticky topbar + coordinated sticky filter bars, dynamic Recharts theme styling, server-side pagination, and zero silent fallback to demo data when offline.

---

## Technology Stack

| Layer | Technologies Used |
| --- | --- |
| **Language & Runtime** | Python `3.14.2`, Node.js `v24.21.0`, npm `11.19.0` |
| **ETL & Data Validation** | `pandas==3.1.2`, `python-dotenv==1.2.4` |
| **Database** | MySQL Server `8.0.46` (`InnoDB`), `mysql-connector-python==26.10.0` |
| **Backend API** | `fastapi==0.165.2`, `uvicorn==0.56.0`, `httpx==0.29.0`, Pydantic v2 |
| **Security & Auth** | `argon2-cffi==25.1.0`, `PyJWT==2.15.1`, `email-validator==2.4.0` |
| **Frontend** | React `18.3.1`, Vite `6.4.6`, React Router `7.1.5`, Recharts `2.15.1`, `lucide-react` |
| **Testing** | `pytest==9.2.0` (`42` automated ETL, SQL, API, and auth tests) |

---

## Architecture

```mermaid
flowchart LR
    A["Synthetic CSVs<br/>(data/sample/*.csv)"] --> B["Python ETL Pipeline<br/>(src/marketing_pulse/)"]
    B -->|Valid Upserts| C["MySQL 8.0 Database<br/>(marketing_pulse: 10 Tables)"]
    B -->|Rejected Rows| Q["Quarantine CSVs &<br/>DQ Audit Tables"]
    C --> D["7 SQL Analytics Views<br/>(sql/analytics.sql)"]
    D --> E["FastAPI REST API<br/>(Argon2id + HttpOnly JWT + CORS)"]
    E --> F["React + Vite Dashboard<br/>(MarketIQ: 8 Pages, Dark/Light UI)"]
```

- **Ingestion & Audit Boundary:** Raw CSV rows never enter analytics tables until schema validation, type checks, deduplication, and foreign-key verification complete.
- **SQL & API Separation:** Analytical formulas live inside MySQL views (`sql/analytics.sql`), while FastAPI (`src/marketing_pulse/api/queries.py`) adds parameterized date/attribute slicing and pagination.
- **Frontend Contract:** `frontend/src/services/analyticsService.js` communicates directly with FastAPI using `credentials: 'include'` and renders explicit `API CONNECTED` / `API OFFLINE` and retry states via `ApiStateNotice.jsx`.

---

## ETL Pipeline

Entrypoint: [`run_etl.py`](run_etl.py) -> [`src/marketing_pulse/pipeline.py`](src/marketing_pulse/pipeline.py)

1. **Ingestion ([`ingest.py`](src/marketing_pulse/ingest.py)):** Reads CSV files from `data/sample/` (`campaigns.csv`, `web_events.csv`, `crm_leads.csv`), enforces non-empty files, and verifies all required source columns.
2. **Cleaning ([`clean.py`](src/marketing_pulse/clean.py)):** Normalizes whitespace, standardizes status/channel/stage casing, parses numeric/date fields safely, and performs deterministic deduplication (logging deduplicated rows as `WARNING` data-quality issues).
3. **Validation ([`validate.py`](src/marketing_pulse/validate.py)):** Enforces domain rules (positive metrics, non-negative spend, valid dates/stages) and cross-source referential integrity (`campaign_id` existence across web events and leads). Failed rows are written to `data/quarantine/<run_id>_quarantine.csv` and recorded as `ERROR` rows in `data_quality_issues`.
4. **Transformation ([`transform.py`](src/marketing_pulse/transform.py)):** Prepares dimension (`dim_campaigns`, `dim_accounts`) and fact (`fact_campaign_performance`, `fact_web_events`, `fact_leads`) record batches.
5. **Idempotent Load ([`db.py`](src/marketing_pulse/db.py)):** Executes parameterized batch upserts (`ON DUPLICATE KEY UPDATE`) inside MySQL transactions and updates the `etl_runs` execution record (`SUCCESS`, `PARTIAL_SUCCESS`, or `FAILED`).

---

## Database Schema & Seven Analytics Views

Schema DDL lives in [`sql/schema.sql`](sql/schema.sql) and repeatable auth tables in [`sql/migrations/001_add_auth_tables.sql`](sql/migrations/001_add_auth_tables.sql).

### Tables (`10` InnoDB Tables in `marketing_pulse`)

| Category | Tables |
| --- | --- |
| **Dimensions** | `dim_campaigns`, `dim_accounts` |
| **Facts** | `fact_campaign_performance`, `fact_web_events`, `fact_leads` |
| **Observability & DQ** | `etl_runs`, `data_quality_issues` |
| **Authentication** | `users`, `password_reset_tokens`, `revoked_tokens` |

### Seven Analytical Views ([`sql/analytics.sql`](sql/analytics.sql))

| View Name | Analytical Purpose & Implemented Rules |
| --- | --- |
| `vw_campaign_metrics` | Campaign impressions, clicks, spend, CTR %, CPC, attributed converted leads (`is_converted = 1`), attributed revenue, and ROI %. Avoids join fan-out via pre-aggregated CTEs; returns `NULL` ROI when spend is `0`. |
| `vw_account_pulse` | Computes the explainable rule-based **Pulse Score** (not AI): `(high_intent_events * 15) + (standard_events * 4) + (distinct_campaign_touches * 6) + max_lead_stage_points` and assigns `High` (`>= 75`), `Medium` (`40–74`), or `Low` (`< 40`). |
| `vw_channel_summary` | Aggregates impressions, clicks, spend, attributed leads, revenue, CTR %, and channel ROI from channel-level `SUM(revenue)` and `SUM(spend)`—never by averaging campaign ROI percentages. Returns `NULL` when total spend is `0`. |
| `vw_lead_analytics` | Account-joined lead-level dataset classifying each lead as `Campaign-Attributed` vs. `Unattributed` (`campaign_id IS NULL`). |
| `vw_lead_attribution_split` | Reconciles `Campaign-Attributed` vs. `Unattributed` lead counts, converted leads, and revenue back to total CRM revenue. |
| `vw_funnel_stages` | Cumulative snapshot funnel across `Lead -> MQL -> SQL -> Opportunity -> Closed-Won` excluding `Disqualified` leads from stage progression, while reporting `disqualified_at_stage` and `disqualified_leads_total` separately. |
| `vw_dq_summary` | Summarizes `data_quality_issues` and `etl_runs` metrics by `source_name`, `issue_type`, `severity`, and batch run. |

---

## Authentication & Security

Implemented in [`src/marketing_pulse/api/auth_security.py`](src/marketing_pulse/api/auth_security.py), [`auth_routes.py`](src/marketing_pulse/api/auth_routes.py), [`dependencies.py`](src/marketing_pulse/api/dependencies.py), and [`email_service.py`](src/marketing_pulse/api/email_service.py):

- **Password Hashing & Timing Equalization:** Passwords are hashed using **Argon2id** (`argon2-cffi`). Unknown emails run a dummy Argon2 verification (`equalize_missing_user_timing`) before returning generic `401 Invalid email or password.` responses.
- **Session Cookies & JWT Validation:** HS256 JWTs (`PyJWT`) are stored in `HttpOnly`, `SameSite=Lax` cookies (`mp_access_token`; `COOKIE_SECURE` configurable for production HTTPS) with `Authorization: Bearer` header support for API clients. Every protected request checks signature, expiration, `revoked_tokens` (`jti`), `is_active`, and `users.token_version`.
- **Global Session Invalidation:** `/api/v1/auth/logout` revokes the token `jti`; `/api/v1/auth/change-password` and `/api/v1/auth/reset-password` increment `token_version` in MySQL, immediately invalidating all prior sessions.
- **Login Throttling:** Sliding-window rate limiter enforces `5` failed attempts per 15 minutes per `(client_ip, email)` and `20` per IP (`HTTP 429` with `Retry-After`).
- **Role Safety:** Public `POST /api/v1/auth/signup` always forces `role = 'analyst'` and rejects client-supplied privileged roles.
- **Password Reset Recovery:** Generates cryptographically random tokens (`secrets.token_urlsafe(32)`), stores only SHA-256 digests in `password_reset_tokens`, returns non-enumerating responses for unknown emails, and returns honest `HTTP 503` if `SMTP_*` variables are not configured.
- **Endpoint Protection:** All 9 analytics/filter routes require `Depends(get_current_user)` (`HTTP 401` unauthenticated); `/api/v1/health` stays public with MySQL health and latest ETL metadata only.
- **SQL & Error Safety:** Parameterized `%s` SQL queries across ETL, auth, and analytics; unhandled errors return safe JSON messages (`500`/`503`) with zero credentials or tracebacks.

---

## Eight Dashboard Pages

All analytics views live under React Router routes protected by [`ProtectedRoute.jsx`](frontend/src/components/ProtectedRoute.jsx), sharing [`Layout.jsx`](frontend/src/components/Layout.jsx), [`Sidebar.jsx`](frontend/src/components/Sidebar.jsx), and [`Topbar.jsx`](frontend/src/components/Topbar.jsx):

| Route | Page Component | Key Visuals & Controls |
| --- | --- | --- |
| `/` | [`OverviewPage.jsx`](frontend/src/pages/OverviewPage.jsx) | Executive KPIs, Spend vs. Attributed Revenue weekly trend, Channel ROI % bar chart, top campaigns & accounts tables, sticky Channel/Region filters |
| `/campaigns` | [`CampaignsPage.jsx`](frontend/src/pages/CampaignsPage.jsx) | Campaign spend/revenue bar chart, weekly CTR/CPC line chart, attribution & zero-spend notes, sticky Search/Channel/Status filters |
| `/accounts` | [`AccountsPage.jsx`](frontend/src/pages/AccountsPage.jsx) | Explainable Pulse Score formula card, tier distribution, stacked score breakdown chart, sticky Industry/Size/Region/Tier filters |
| `/leads` | [`LeadsPage.jsx`](frontend/src/pages/LeadsPage.jsx) | Campaign-Attributed vs. Unattributed revenue reconciliation, stage distribution, weekly lead trend, server-paginated table, sticky Channel/Stage/Status/Attribution filters |
| `/channels` | [`ChannelsPage.jsx`](frontend/src/pages/ChannelsPage.jsx) | Channel Spend vs. Revenue and CTR/ROI comparison charts, sticky Channel/Objective filters |
| `/funnel` | [`FunnelPage.jsx`](frontend/src/pages/FunnelPage.jsx) | Cumulative stage progression bar chart, stage-to-stage drop-off chart, separate Disqualified summary, sticky Channel/Region filters |
| `/pipeline` | [`PipelinePage.jsx`](frontend/src/pages/PipelinePage.jsx) | ETL run throughput stacked chart (`Loaded`, `Duplicates Removed`, `Quarantined`), execution duration trend, run ledger, sticky Run Status filter |
| `/data-quality` | [`DataQualityPage.jsx`](frontend/src/pages/DataQualityPage.jsx) | Quarantine issues by source (`ERROR` vs. `WARNING`), quarantine rate trend, server-paginated issue ledger, sticky Source/Issue Type/Severity filters |

Additional Account & Auth Routes: `/profile` ([`ProfilePage.jsx`](frontend/src/pages/ProfilePage.jsx) for user metadata & password change), `/login`, `/signup`, `/forgot-password`, and `/reset-password`.

---

## Screenshots

### Overview Dashboard
![Overview Dashboard](docs/screenshots/overview.png)
*Executive overview featuring total ad spend, campaign-attributed vs. unattributed revenue reconciliation, blended ROI, deterministic Account Pulse Score average, latest ETL run status, weekly performance trends, and channel ROI comparison.*

### Campaign Analytics
![Campaign Analytics](docs/screenshots/campaigns.png)
*Campaign-level spend vs. attributed revenue comparison, dual-axis clicks and spend trends, sticky search/channel/status filter controls, and zero-spend safe ROI metrics.*

### Lead Analytics
![Lead Analytics](docs/screenshots/leads.png)
*CRM lead performance tracking with separate attributed (`$183,400`) vs. unattributed (`$16,500`) revenue reconciliation, funnel stage volume breakdown, and acquisition vs. conversion trends.*

### Data Quality Reports
![Data Quality Reports](docs/screenshots/data-quality.png)
*ETL observability and data hygiene metrics displaying logged validation errors vs. deduplication warnings across sources alongside batch quarantine and duplicate rates.*

---

## Project Structure

```text
Marketing-Pulse/
├── AGENTS.md
├── Project.md
├── README.md
├── .env.example
├── .gitignore
├── requirements.txt
├── pyproject.toml
├── run_etl.py                              # CLI entrypoint for the Python ETL pipeline
├── run_api.py                              # Uvicorn launcher for the FastAPI REST API
├── data/
│   ├── quarantine/                         # Rejected ETL records per run (gitignored)
│   └── sample/                             # Synthetic B2B CSVs (campaigns, web_events, crm_leads)
├── sql/
│   ├── schema.sql                          # MySQL 8.0 DDL (10 tables)
│   ├── analytics.sql                       # 7 MySQL analytical views
│   └── migrations/
│       └── 001_add_auth_tables.sql         # Repeatable auth migration
├── src/
│   └── marketing_pulse/
│       ├── __init__.py
│       ├── config.py                       # Env loaders for DB, Auth, SMTP, and Paths
│       ├── db.py                           # Parameterized MySQL connection & batch upsert helpers
│       ├── models.py                       # Typed ETL batch/quarantine models
│       ├── ingest.py                       # CSV reader & required-header validation
│       ├── clean.py                        # Normalization & deterministic deduplication
│       ├── validate.py                     # Row/FK validation & quarantine splitting
│       ├── transform.py                    # Dimension & fact row preparation
│       ├── pipeline.py                     # End-to-end ETL orchestration
│       └── api/
│           ├── __init__.py
│           ├── main.py                     # FastAPI app factory, CORS, safe 500 handler
│           ├── routes.py                   # Health + 9 protected GET analytics routes
│           ├── queries.py                  # Parameterized SQL queries & view aggregations
│           ├── schemas.py                  # Analytics response & filter schemas
│           ├── auth_routes.py              # Signup, login, logout, me, change/forgot/reset password
│           ├── auth_schemas.py             # Pydantic auth payloads & validation
│           ├── auth_security.py            # Argon2id, JWT cookies, reset digests, rate limiter
│           ├── dependencies.py             # get_current_user session dependency
│           └── email_service.py            # SMTP reset-link dispatcher
├── tests/
│   ├── test_etl_pipeline.py
│   ├── test_sql_analytics.py
│   ├── test_api.py
│   └── test_auth.py
├── frontend/
│   ├── public/
│   │   └── favicon.svg                     # MarketIQ SVG browser favicon
│   ├── index.html                          # Pre-render mp_theme script + page title
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx                         # Public auth routes + ProtectedRoute dashboard shell
│       ├── main.jsx                        # ThemeProvider + AuthProvider root
│       ├── components/                     # MarketIQLogo, Layout, Sidebar, Topbar, Charts, Tables
│       ├── context/                        # AuthContext, ThemeContext
│       ├── hooks/                          # useApiQuery
│       ├── pages/                          # 8 dashboard pages + 5 auth/profile pages
│       ├── services/                       # analyticsService.js (FastAPI client)
│       ├── styles/                         # tokens.css (dark/light tokens), dashboard.css
│       └── utils/                          # formatters.js
└── docs/
    ├── PROJECT_PROGRESS.md
    ├── ISSUE_LOG.md
    ├── DECISION_LOG.md
    ├── CHAT_HANDOFF.md
    └── FRONTEND_DESIGN_SPEC.md
```

---

## Installation & Local Setup

### Prerequisites
- **Python 3.14.2**
- **MySQL Server 8.0+** (verified on `8.0.46`, reachable on `127.0.0.1:3306`)
- **Node.js & npm** (verified on Node `v24.21.0`, npm `11.19.0`)

### 1. Python Virtual Environment & Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Frontend Dependencies
```powershell
cd frontend
npm install
cd ..
```

### 3. MySQL Schema, Auth Migration & Analytical Views
Execute the SQL scripts in order against your local MySQL 8.0 server:
1. [`sql/schema.sql`](sql/schema.sql) — creates `marketing_pulse` and all 10 tables.
2. [`sql/migrations/001_add_auth_tables.sql`](sql/migrations/001_add_auth_tables.sql) — safe repeatable migration for `users`, `password_reset_tokens`, and `revoked_tokens`.
3. [`sql/analytics.sql`](sql/analytics.sql) — creates all 7 analytical views (`vw_*`).

---

## Environment Configuration (`.env.example`)

Copy [`.env.example`](.env.example) to `.env` (never commit `.env` to Git):

```powershell
Copy-Item .env.example .env
```

| Variable | Example / Default | Purpose |
| --- | --- | --- |
| `MYSQL_HOST` | `localhost` | MySQL server hostname |
| `MYSQL_PORT` | `3306` | MySQL TCP port |
| `MYSQL_USER` | `your_mysql_username` | MySQL username |
| `MYSQL_PASSWORD` | `your_mysql_password` | MySQL password |
| `MYSQL_DATABASE` | `marketing_pulse` | Target MySQL schema |
| `JWT_SECRET_KEY` | *(32+ random chars)* | HS256 signing secret (generate via `python -c "import secrets; print(secrets.token_hex(32))"`) |
| `JWT_EXPIRE_MINUTES` | `60` | Access-token cookie lifetime in minutes |
| `PASSWORD_RESET_EXPIRE_MINUTES` | `15` | Single-use password reset token lifetime |
| `COOKIE_SECURE` | `false` | `false` for local HTTP; set `true` under HTTPS production |
| `COOKIE_SAMESITE` | `lax` | Cookie `SameSite` policy (`lax`, `strict`, or `none`) |
| `APP_FRONTEND_URL` | `http://127.0.0.1:5173` | Frontend base URL used in reset-password email links |
| `CORS_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | Allowed browser origins for FastAPI CORS |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | `smtp.example.com` / placeholders | Real SMTP settings for `/api/v1/auth/forgot-password` (placeholders cleanly trigger `HTTP 503`) |

---

## Running ETL, Backend & Frontend

### 1. Run the ETL Pipeline
```powershell
.\.venv\Scripts\python.exe run_etl.py
```
Loads valid records from `data/sample/*.csv` into MySQL and writes rejected records to `data/quarantine/`.

### 2. Start the FastAPI Backend (Terminal 1)
```powershell
.\.venv\Scripts\python.exe run_api.py
```
- API Base URL: `http://127.0.0.1:8000`
- Interactive Swagger / OpenAPI Docs: `http://127.0.0.1:8000/docs`

### 3. Start the React Frontend (Terminal 2)
```powershell
cd frontend
npm run dev
```
*(Optional: configure `VITE_API_BASE_URL` if hosting FastAPI on another URL; defaults to `http://127.0.0.1:8000`.)*

### 4. Build the Frontend Production Bundle
```powershell
npm --prefix frontend run build
```

Open `http://127.0.0.1:5173/` to sign up (`/signup`) or log in (`/login`) and explore all eight dashboard pages.

---

## Executing Tests

### Backend, ETL, SQL Analytics & Auth Suite (`pytest`)
Ensure MySQL 8.0 is running with `.env` configured, then run:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

| Test Module | Coverage Scope |
| --- | --- |
| [`tests/test_etl_pipeline.py`](tests/test_etl_pipeline.py) | Missing/empty CSV errors, schema validation, deduplication, quarantine counts |
| [`tests/test_sql_analytics.py`](tests/test_sql_analytics.py) | Fan-out prevention, channel ROI totals, zero-spend `NULL`, rule-based Pulse formula, cumulative funnel & DQ reconciliation |
| [`tests/test_api.py`](tests/test_api.py) | Read-only enforcement, filter combinations, pagination, empty results, `422` validation, `503` DB failure handling, CORS |
| [`tests/test_auth.py`](tests/test_auth.py) | `401` enforcement across all 10 protected routes, Argon2id signup & `409`, rate limiting (`429`), logout revocation, password rotation, SMTP `503` & single-use reset flow |

### Frontend Production Build Verification
```powershell
npm --prefix frontend run build
```

---

## Synthetic Dataset Limitations & Assumptions

- **Synthetic Sample Scale & Intentional Defects:** Source files in `data/sample/` (`campaigns.csv` 32 rows, `web_events.csv` 25 rows, `crm_leads.csv` 20 rows) are synthetic B2B datasets constructed with intentional quality errors to validate ETL cleaning and quarantine paths. They do not represent real business metrics.
- **Deterministic Account Engagement (Not AI):** Account Pulse Scores use a fixed, auditable SQL formula (`15` high-intent web, `4` standard web, `6` per distinct campaign touch, plus max CRM stage points) so every score can be reconciled back to source rows.
- **Cumulative Snapshot Funnel:** Because `fact_leads` captures current `lead_stage` without historical stage-transition timestamps, `vw_funnel_stages` treats active leads at stage $k$ as having progressed through stages $1..k$, while excluding `Disqualified` leads from stage progression and reporting them separately.
- **Attribution Separation & Zero-Spend ROI:** Revenue attribution requires a direct `campaign_id` on converted CRM leads (`is_converted = 1`). Unattributed leads (`campaign_id IS NULL`) are reported separately to keep campaign ROI accurate while reconciling total CRM revenue. Zero-spend campaigns/channels return SQL `NULL` (rendered as `N/A`) instead of artificial percentages, and channel ROI is always computed from aggregated channel totals.

---

## Future Improvements

- **Shared Distributed Rate Limiting:** Move `LoginRateLimiter` from process-local memory to Redis or MySQL for multi-worker Uvicorn/Gunicorn production deployments.
- **Historical Lead Stage Audit Log:** Add a `fact_lead_stage_history` table so funnel conversion velocity and cohort drop-off timings can be measured longitudinally.
- **Automated Orchestration (Phase 6):** Package recurring ETL batch scheduling with Apache Airflow (via Docker/WSL2) once scaling beyond manual CLI batches.
- **CI Workflow & Frontend Component Tests:** Add GitHub Actions CI running `pytest` + `npm run build` and add Vitest/Playwright UI tests alongside the backend suite.
