# Chat Handoff — Marketing Pulse

Use this file when starting a new conversation so work resumes seamlessly from the verified repository state.

---

## 1. Current Verified State (As of 2026-12-08)

- **Completed Phase:** Phases 0–5 + Auth + UX Polish + MarketIQ Rebranding + Pre-GitHub Cleanup + Option 5 Redesign (Stage 1 Chrome & Stage 2 Executive Overview Components Complete; Stage 3 Pending Approval).
- **Verified Environment:**
  - Python `3.14.2` virtual environment created at `.venv/`.
  - Phase 1 dependencies installed in `.venv/` and import-verified:
    - `pandas==3.1.2`
    - `mysql-connector-python==26.10.0`
    - `python-dotenv==1.2.4`
    - `pytest==9.2.0`
  - Local MySQL Server `8.0.46` installed (`C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe`); Windows service `MySQL80` is `Running` (`Automatic`) and `127.0.0.1:3306` is reachable.
  - Note: `mysql.exe` is not on `PATH` (must invoke via full path if using CLI, or connect via `mysql-connector-python`).
  - `.env` configured locally by user (never committed or logged); authenticated connection to MySQL Server `8.0.46` (`localhost:3306`) verified.
  - `marketing_pulse` database created and initialized from `sql/schema.sql`: 7 `InnoDB` tables (`etl_runs`, `data_quality_issues`, `dim_campaigns`, `dim_accounts`, `fact_campaign_performance`, `fact_web_events`, `fact_leads`), 7 PKs, 1 unique key (`uq_campaign_metric_date`), 9 foreign keys, and 6 `CHECK` constraints verified in `information_schema`.
  - Synthetic B2B CSVs created under `data/sample/`: `campaigns.csv` (32 rows), `web_events.csv` (25 rows), `crm_leads.csv` (20 rows) including intentional data-quality edge cases.
  - Phase 2 ETL package (`src/marketing_pulse/` + `run_etl.py` + `tests/test_etl_pipeline.py`) verified: `pytest -v` (`5 passed`) and two live runs of `run_etl.py` against MySQL `8.0.46` (`PARTIAL_SUCCESS`: `read=77`, `valid=61`, `duplicates_removed=4`, `quarantined=12`, `loaded=61`).
  - Live MySQL table counts verified after 2 runs (idempotency confirmed): `dim_campaigns=8`, `dim_accounts=10`, `fact_campaign_performance=25`, `fact_web_events=21`, `fact_leads=15`, `etl_runs=2`, `data_quality_issues=32`.
  - Quarantine CSVs written to `data/quarantine/` (gitignored).
  - Repeatable migration `sql/migrations/001_add_auth_tables.sql` executed twice against MySQL `8.0.46` (`users`, `password_reset_tokens`, `revoked_tokens` added; all 7 existing tables, row counts, constraints, and 7 SQL views preserved).
  - Backend auth implemented (`src/marketing_pulse/api/auth_security.py`, `auth_schemas.py`, `email_service.py`, `dependencies.py`, `auth_routes.py`): Argon2id hashing, `HttpOnly` `SameSite=Lax` JWT cookies (`COOKIE_SECURE=false` locally), login throttling (`429`), `jti` revocation, `token_version` rotation, analyst-only public signup, and real SMTP password reset (`503` when SMTP is unconfigured).
  - All 9 analytics/filter endpoints protected (`401` unauthenticated); `/api/v1/health` public.
  - React auth integrated (`AuthContext.jsx`, `ProtectedRoute.jsx`, `LoginPage.jsx`, `SignupPage.jsx`, `ForgotPasswordPage.jsx`, `ResetPasswordPage.jsx`, `ProfilePage.jsx`) using `credentials: 'include'`.
  - Verification: `npm --prefix frontend run build` (`2045` modules, `✓ built in 4.26s`), `pytest -v` (`42 passed in 4.40s` across `test_api.py`, `test_auth.py`, `test_etl_pipeline.py`, `test_sql_analytics.py`), and headless Chrome CDP checks verified MarketIQ branding, `MarketIQLogo.jsx` + `favicon.svg`, sticky layout across all 8 routes, and `mp_theme` persistence across real `Page.reload()`, navigation, logout, and login.
  - Frontend UX & Branding: **MarketIQ** branding (`B2B Marketing Intelligence & Analytics Platform`) with standalone SVG `MarketIQLogo.jsx` and `frontend/public/favicon.svg`, `ThemeContext.jsx` reading `mp_theme` from `localStorage` first + synchronous `useLayoutEffect` & `frontend/index.html` pre-render script, full `[data-theme="light"]` tokens (`tokens.css`, `dashboard.css`), dynamic `useChartTheme()` across all 8 dashboard pages, `Topbar.jsx` initials avatar + profile dropdown + theme toggle, `ProfilePage.jsx` `#change-password` anchor scroll/focus, viewport-locked `.app-shell` (`100dvh`), and uniform sticky `.filter-bar` across all 8 dashboard pages.
  - Option 5 Redesign (Stages 1–2): Updated design tokens (`tokens.css`, `dashboard.css`, `chartTheme.js`), teal/gold `MarketIQLogo.jsx` + `favicon.svg`, `Sidebar.jsx`, `Topbar.jsx`, `Layout.jsx`, horizontal `KpiCard.jsx`, `ChartCard.jsx`, sortable `DataTable.jsx`, `CommandCenterVisuals.jsx` (`FunnelTrapezoidPanel`, `RegionalInsightsPanel`, `TopCampaignRoiPanel`), and `OverviewPage.jsx` (`Marketing Command Center`) using unmodified live FastAPI endpoints. Remaining 7 dashboard pages await Stage 3 approval.
  - Note: Local `.env` has `JWT_SECRET_KEY` and `COOKIE_SECURE=false` configured; `SMTP_*` credentials are not configured yet, so `/forgot-password` returns honest `503` until real SMTP settings are added.
- **Not Yet Implemented / Deferred:**
  - Manual Chrome/Edge visual click-through of login, protected dashboard pages, `/profile`, and logout at `http://127.0.0.1:5173/`.
  - Optional SMTP credentials in `.env` for live password-reset email delivery.
  - No Apache Airflow setup yet (Phase 6, optional — requires WSL2 or Docker on Windows).

---

## 2. Files Currently in Repository

- `AGENTS.md` (repository coding/process rules)
- `Project.md` (assessment & mentorship playbook)
- `README.md` (updated for Phase 0)
- `.env.example` (MySQL placeholder config)
- `.gitignore` (excludes `.venv/`, `.env`, `data/quarantine/`, caches, logs)
- `requirements.txt` (pinned Phase 1 dependencies)
- `docs/PROJECT_PROGRESS.md`
- `docs/ISSUE_LOG.md`
- `docs/DECISION_LOG.md`
- `docs/CHAT_HANDOFF.md`
- `sql/migrations/001_add_auth_tables.sql` (repeatable MySQL auth migration)
- `src/marketing_pulse/api/*`, `run_api.py`, `tests/test_api.py`, `tests/test_auth.py` (FastAPI analytics + auth API & 31 API/auth tests)
- `sql/analytics.sql`, `tests/test_sql_analytics.py` (Phase 3 SQL analytical views & DB verification tests)
- `pyproject.toml`, `run_etl.py`, `src/marketing_pulse/*`, `tests/test_etl_pipeline.py` (Phase 2 ETL & tests)
- `sql/schema.sql` (MySQL 8.0 DDL for `marketing_pulse`)
- `data/sample/campaigns.csv`, `data/sample/web_events.csv`, `data/sample/crm_leads.csv`
- `docs/FRONTEND_DESIGN_SPEC.md` (8-page dark-theme dashboard design & backend data mapping)
- `frontend/` (React + Vite dashboard integrated with live FastAPI + MySQL via `analyticsService.js`, `useApiQuery.js`, `ApiStateNotice.jsx`)

---

## 3. Critical Rules & Constraints to Carry Forward

1. **Always check real repository files first** — never assume features exist without verifying.
2. **Never hardcode or print MySQL credentials** — load via `.env` and `python-dotenv`.
3. **Explainable Engagement Scoring:** Must be a documented rule-based formula (never call it AI).
4. **Explicit ROI Attribution:** Document attribution model, required source fields, and zero-spend/null edge cases before writing ROI SQL/code.
5. **No Fake Metrics:** Frontend components must bind only to verified FastAPI/MySQL data (never substitute hardcoded data as live functionality).
6. **Update all four `docs/` files and `README.md`** after every milestone.

---

## 4. Exact Next Task

**Review Stage 2 & Proceed to Stage 3 (Upon User Approval):**
1. Inspect `Marketing Command Center` (`/`) at `http://127.0.0.1:5173/` across Dark & Light themes, desktop (`1280px+`), tablet (`1024px`), and mobile (`375px`).
2. After approval, apply Option 5 series colors and visual consistency across the remaining 7 dashboard pages (`Campaigns`, `Accounts`, `Leads`, `Channels`, `Funnel`, `Pipeline`, `Data Quality`) + `ProfilePage`/Auth pages in **Stage 3**, followed by full **Stage 4** regression testing.
