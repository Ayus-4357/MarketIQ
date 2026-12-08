# MarketIQ

B2B Marketing Intelligence & Analytics Platform.

> **Current Status:** Phases 0–5, the **Authentication & Session Security System** (MySQL auth migration, Argon2id hashing, `HttpOnly` JWT cookies, login throttling, single-use SMTP password recovery, protected FastAPI endpoints, and protected React routes), and **MarketIQ** frontend UX enhancements (responsive sticky navigation/filters, initials profile dropdown, dark/light themes, SVG brand identity) are complete and verified. Optional Airflow orchestration remains deferred.

*(Note: Internal Python package `src/marketing_pulse/` and MySQL database `marketing_pulse` preserve their original identifiers for stability.)*

## Overview

**MarketIQ** is a full-stack B2B marketing data engineering and analytics application built to ingest, validate, clean, deduplicate, transform, and analyze synthetic B2B marketing data from three sources:
- Campaign performance CSV files (`data/sample/campaigns.csv`)
- Website activity / engagement events (`data/sample/web_events.csv`)
- CRM lead records (`data/sample/crm_leads.csv`)

Validated data is stored in **MySQL 8.0**, analyzed via 7 SQL views (`sql/analytics.sql`), exposed through a **FastAPI** REST API (`src/marketing_pulse/api/`), and rendered in a **React + Vite** dashboard (`frontend/`) with dark/light theme support (`mp_theme`).

## Architecture

```text
CSV Sources -> Validation, Cleaning & Dedup (Pandas ETL) -> MySQL 8.0 Schema -> SQL Analytics Views -> FastAPI REST API (Auth + Analytics) -> React Dashboard (MarketIQ)
```

## Technology Stack

- **Data Processing & Testing:** Python 3.14.2, Pandas 3.1.2, Pytest 9.2.0, python-dotenv 1.2.4
- **Database:** MySQL Server 8.0.46 (`mysql-connector-python 26.10.0`)
- **Backend API & Auth:** FastAPI 0.165.2, Uvicorn 0.56.0, HTTPX 0.29.0, Pydantic 2.14.4 (`pydantic_core 2.50.5`), `argon2-cffi 25.1.0`, `PyJWT 2.15.1`, `email-validator 2.4.0`
- **Frontend:** React 18.3.1, Vite 6.4.6, React Router 7, Recharts 2.15, Lucide React (`node v24.21.0`, `npm 11.19.0`)
- **Optional Orchestration (Deferred):** Apache Airflow (subject to WSL2/Docker availability on Windows)

## Project Structure

```text
Marketing-Pulse/
├── AGENTS.md
├── Project.md
├── README.md
├── .env.example
├── .gitignore
├── requirements.txt
├── pyproject.toml                  # Pytest pythonpath configuration
├── run_etl.py                      # CLI entrypoint for the ETL pipeline
├── run_api.py                      # Uvicorn launcher for the FastAPI server
├── .venv/                          # Local Python 3.14.2 virtual environment (gitignored)
├── data/
│   ├── quarantine/                 # Rejected ETL records per run (gitignored)
│   └── sample/                     # Synthetic B2B CSVs with intentional DQ edge cases
│       ├── campaigns.csv
│       ├── web_events.csv
│       └── crm_leads.csv
├── sql/
│   ├── migrations/
│   │   └── 001_add_auth_tables.sql # Repeatable auth migration (users, resets, revoked_tokens)
│   ├── schema.sql                  # MySQL 8.0 DDL (10 tables: dims, facts, audit/DQ, auth)
│   └── analytics.sql               # MySQL 8.0 analytical views (7 views: ROI, Pulse, Funnel, DQ)
├── src/
│   └── marketing_pulse/            # Modular ETL & FastAPI package
│       └── api/                    # FastAPI app, auth routes/security/email, schemas, queries, routes
├── tests/
│   ├── test_etl_pipeline.py
│   ├── test_sql_analytics.py
│   ├── test_api.py
│   └── test_auth.py
├── frontend/                       # MarketIQ React + Vite dashboard (dark/light themes, 8 analytics pages + profile/auth)
│   ├── public/favicon.svg          # Standalone MarketIQ SVG favicon
│   └── src/components/MarketIQLogo.jsx
└── docs/
    ├── PROJECT_PROGRESS.md
    ├── ISSUE_LOG.md
    ├── DECISION_LOG.md
    ├── CHAT_HANDOFF.md
    └── FRONTEND_DESIGN_SPEC.md
```

## Prerequisites

- **Python:** 3.14.2
- **Node.js & npm:** Node v24.x / npm 11.x (tested on `v24.21.0` / `11.19.0`)
- **MySQL Server:** 8.0.46 (`MySQL80` reachable on `127.0.0.1:3306`)

## Setup & Installation

1. Create and activate the Python virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install Python dependencies:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Configure environment variables (never commit `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` with your local `MYSQL_*`, `JWT_SECRET_KEY` (at least 32 characters), `COOKIE_SECURE` (`false` for local HTTP, `true` for HTTPS production), `CORS_ORIGINS`, and optional `SMTP_*` settings for password-reset emails (when `SMTP_*` are unconfigured, `/api/v1/auth/forgot-password` returns HTTP `503`).

4. Initialize the `marketing_pulse` MySQL schema (`sql/schema.sql`, repeatable migration `sql/migrations/001_add_auth_tables.sql`, and analytical views `sql/analytics.sql`):
   - Core tables: `etl_runs`, `data_quality_issues`, `dim_campaigns`, `dim_accounts`, `fact_campaign_performance`, `fact_web_events`, `fact_leads`.
   - Auth tables: `users`, `password_reset_tokens`, `revoked_tokens`.
   - Analytical views: `vw_campaign_metrics`, `vw_account_pulse`, `vw_channel_summary`, `vw_lead_analytics`, `vw_lead_attribution_split`, `vw_funnel_stages`, `vw_dq_summary`.

5. Run the ETL pipeline and full `pytest` verification suite:
   ```powershell
   .\.venv\Scripts\python.exe run_etl.py
   .\.venv\Scripts\python.exe -m pytest -v
   ```

## Running MarketIQ (Full-Stack)

1. Start the FastAPI backend (Terminal 1):
   ```powershell
   .\.venv\Scripts\python.exe run_api.py
   ```
   API runs at `http://127.0.0.1:8000` (Swagger UI: `http://127.0.0.1:8000/docs`).

2. Install frontend dependencies and start Vite dev server (Terminal 2):
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   *(Optional: set `VITE_API_BASE_URL` if running FastAPI on another host/port; defaults to `http://127.0.0.1:8000`.)*

3. Build the frontend production bundle (`frontend/dist/`, gitignored):
   ```powershell
   npm --prefix frontend run build
   ```

4. Open `http://127.0.0.1:5173/` in your browser:
   - Unauthenticated visitors redirect to `/login`; `/signup` registers an `analyst` account.
   - All 9 analytics/filter API routes enforce authentication (`HttpOnly`, `SameSite=Lax` JWT cookie; `401` unauthenticated); `/api/v1/health` remains public with connectivity and latest ETL metadata only.
   - Topbar provides live `API CONNECTED` / `API OFFLINE` status, Global Date Range slicing, dark/light theme toggle (`mp_theme` in `localStorage`), and a profile dropdown (`full_name`, `email`, `role`, `My Profile`, `Change Password`, `Logout`). `/profile` displays account details and password rotation.

## Synthetic Dataset & Model Assumptions

- **Synthetic Dataset Limitations:** All CSVs under `data/sample/` (`campaigns.csv`, `web_events.csv`, `crm_leads.csv`) are small, clearly labeled synthetic B2B datasets containing intentional data-quality defects (null required fields, invalid values, duplicates) to exercise validation and quarantine workflows. Metrics do not represent real customer or revenue data.
- **Deterministic Rule-Based Account Engagement ("Pulse") Score (Not AI):**
  - Computed transparently in SQL (`vw_account_pulse`) from auditable signals:
    `(High-Intent Web Events × 15) + (Standard Web Events × 4) + (Distinct Campaign Touches × 6) + Max Lead Stage Points`
    where high-intent events are `demo_request` / `pricing_view`, and stage points are `Closed-Won = 45`, `Opportunity = 35`, `SQL = 25`, `MQL = 15`, `Lead = 5`, `None = 0`.
  - Engagement Tiers: **High** (`>= 75`), **Medium** (`40–74`), **Low** (`< 40`).
- **Cumulative Snapshot Funnel Assumptions:**
  - `fact_leads` stores each lead's current `lead_stage` snapshot rather than historical stage-transition timestamps.
  - Non-disqualified leads at stage $k$ are counted cumulatively across stages $1..k$ (`Lead -> MQL -> SQL -> Opportunity -> Closed-Won`); **Disqualified** leads are excluded from stage progression and reported separately (`disqualified_at_stage` and `disqualified_leads_total`).
- **Zero-Spend ROI Behavior & Attribution Split:**
  - Attributed revenue uses direct `campaign_id` attribution on converted CRM leads (`is_converted = 1`). Unattributed leads (`campaign_id IS NULL`) are tracked and reported separately so total revenue reconciles without misattribution.
  - ROI is defined as `(Attributed Revenue - Spend) / Spend`. When `Spend = 0` (such as zero-spend campaigns or organic channels), ROI returns SQL `NULL` and renders as `N/A` in the UI.
  - Channel-level ROI in `vw_channel_summary` is aggregated from channel-level `SUM(revenue)` and `SUM(spend)` — never by averaging campaign ROI percentages.

## Testing Summary

- **Automated Backend/ETL/SQL/Auth Tests:** `.\.venv\Scripts\python.exe -m pytest -v` executes `42` tests across `tests/test_etl_pipeline.py`, `tests/test_sql_analytics.py`, `tests/test_api.py`, and `tests/test_auth.py`.
- **Frontend Production Build:** `npm --prefix frontend run build` compiles and bundles the React + Vite application cleanly.

## Continuity Documentation

Project state, decisions, issues, and handoff instructions are tracked in:
- `docs/PROJECT_PROGRESS.md`
- `docs/ISSUE_LOG.md`
- `docs/DECISION_LOG.md`
- `docs/CHAT_HANDOFF.md`
- `docs/FRONTEND_DESIGN_SPEC.md`
