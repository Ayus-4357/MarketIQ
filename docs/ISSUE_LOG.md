# Issue Log — Marketing Pulse

Chronological record of environment findings, errors encountered, root causes, and verified resolutions. Earlier entries must never be deleted; append new entries at the bottom.

---

## 2026-12-08 — Phase 0: Environment Discovery & Setup

### Issue 1: `mysql` command not found on `PATH`
- **Step:** Initial tool inspection (`Get-Command mysql`).
- **Observed Error / Output:** `mysql : NOT FOUND` on `PATH`.
- **Root Cause:** `MySQL Server 8.0` and `MySQL Workbench 8.0` are installed at `C:\Program Files\MySQL\MySQL Server 8.0\`, and `mysql.exe` (`Ver 8.0.46`) exists in `bin\`, but `C:\Program Files\MySQL\MySQL Server 8.0\bin` is not listed in the `PATH` environment variable.
- **Solution Applied:** Verified `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe` directly via full path (`Ver 8.0.46 for Win64 on x86_64`). Python code will connect via `mysql-connector-python` over TCP (`MYSQL_HOST` / `MYSQL_PORT` from `.env`), so missing CLI `PATH` does not block Phase 1. Optional for user later: add `C:\Program Files\MySQL\MySQL Server 8.0\bin` to Windows `PATH` if running `mysql` CLI commands directly.
- **Status:** Resolved / Workaround verified.

### Issue 2: `pip install` failed inside standard sandbox (`getaddrinfo failed`)
- **Step:** Installing Phase 1 packages into `.venv` (`.\.venv\Scripts\python.exe -m pip install pandas mysql-connector-python python-dotenv pytest`).
- **Observed Error:** `NewConnectionError(... Failed to establish a new connection: [Errno 11001] getaddrinfo failed)` and `ERROR: No matching distribution found for pandas`.
- **Root Cause:** Standard sandbox execution intentionally disables outbound network access, preventing `pip` from reaching PyPI.
- **Solution Applied:** Retried the exact `pip install` command outside the network sandbox (`BypassSandbox: true`). All packages installed cleanly with native Python 3.14 (`cp314`) wheels (`pandas==3.1.2`, `mysql-connector-python==26.10.0`, `python-dotenv==1.2.4`, `pytest==9.2.0`), and imports were verified inside the sandbox.
- **Status:** Resolved.

### Issue 3: Localhost MySQL port check & Windows service query blocked inside sandbox
- **Step:** Verifying MySQL Server 8.0 status and port `127.0.0.1:3306` connectivity.
- **Observed Errors:**
  1. `Get-Service '*mysql*'` failed with `InvalidOperationException: Cannot open Service Control Manager on computer '.'`.
  2. `socket.create_connection(('127.0.0.1', 3306))` failed with `PermissionError: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions`.
- **Root Cause:** Windows sandbox restricts Service Control Manager access and local socket connections.
- **Solution Applied:** Ran `Get-Service '*mysql*'` and the TCP socket check on `127.0.0.1:3306` outside the sandbox (`BypassSandbox: true`). Verified `MySQL80` status is `Running` (`StartType: Automatic`) and `127.0.0.1:3306` accepts TCP connections (`MYSQL_PORT_3306_OPEN`).
- **Remaining Gap:** Authenticated SQL login (creating/querying the `marketing_pulse` database) was not yet run because `.env` has not been created by the user yet (no credentials in workspace).
- **Status:** TCP/service connectivity verified; authenticated DB login deferred to Phase 1 setup.

### Issue 4: `node`, `npm`, `git`, `mvn`, `gradle`, `docker` unavailable / unconfirmed on `PATH`
- **Step:** Initial tool inspection.
- **Observed Output:** `git`, `mvn`, `gradle`, `npm`, `docker` reported `NOT FOUND`; `C:\Program Files\nodejs\` appeared in `$env:PATH`, but `Test-Path 'C:\Program Files\nodejs'` returned `False` and `Get-Command node` raised `UnauthorizedAccessException: Access is denied`.
- **Root Cause:** Tools are either not installed on this machine or inaccessible from the sandbox.
- **Impact & Mitigation:** None of these tools are required for Phases 1–3 (ETL + MySQL + SQL analytics + Pytest). Node.js/npm will be checked/installed before Phase 5 (React dashboard), and WSL2/Docker availability will be checked before Phase 6 (Airflow).
- **Status:** Deferred (logged for Phase 5 / Phase 6).

### Issue 5: `java -version` check timed out in sandbox
- **Step:** Initial environment check (`java -version`).
- **Observed Behavior:** `java.exe` exists at `C:\Program Files\Common Files\Oracle\Java\javapath\java.exe`, but `java -version` did not finish within the wait window before a server restart interrupted the background task.
- **Root Cause:** Not investigated further because Java is not part of the selected Python/MySQL/FastAPI/React stack.
- **Status:** Closed / Not needed for current stack.

---

## 2026-12-08 — Phase 0.6: Frontend Prototype & Node.js Discovery

### Issue 6: `node` / `npm` failed in standard sandbox (`Access is denied`) despite being installed on `E:\`
- **Step:** Checking Node.js and npm availability (`node -v; npm -v; where.exe node; where.exe npm`).
- **Observed Behavior:** `where.exe` located `E:\node.exe` and `E:\npm.cmd`, while running `node -v` / `npm -v` inside the sandbox raised `UnauthorizedAccessException: Access is denied`. Also note a stale `C:\Program Files\nodejs\` entry exists in `PATH`.
- **Root Cause:** Node.js (`v24.21.0`) and npm (`11.19.0`) are installed at `E:\` (outside the `e:\Java\java\Marketing-Pulse` workspace boundary), so standard sandbox execution blocks access to `E:\node.exe` and `E:\npm.cmd`.
- **Solution Applied:** Verified `node -v` (`v24.21.0`) and `npm -v` (`11.19.0`), installed frontend dependencies, ran `npm --prefix frontend run build`, and launched the Vite dev server outside the sandbox (`BypassSandbox: true`).
- **Status:** Resolved.

### Issue 7: Avoided Recharts v2 peer-dependency conflict with React 19
- **Step:** Preparing `frontend/package.json` with `recharts@2.15.x`.
- **Risk / Cause:** `recharts` 2.x targets React `<=18` peer dependencies; installing React 19 can trigger peer dependency conflicts or `react-is` runtime issues.
- **Solution Applied:** Pinned `react@^18.3.1` and `react-dom@^18.3.1` alongside `recharts@^2.15.1` (`recharts@2.15.4` installed cleanly with 0 vulnerabilities and `vite build` succeeded).
- **Status:** Resolved (note: npm reported a deprecation notice for `recharts@2.15.4` vs v3; upgrade to v3 can be evaluated later if needed).

---

## 2026-12-08 — Phase 1: MySQL Schema & `.env` Verification

### Issue 8: Initial `.env` missing while `.env.example` was edited directly
- **Step:** Checking `.env` before executing `sql/schema.sql`.
- **Observed Behavior:** `Test-Path .env` returned `False`, while safe key-only inspection showed `IS_PLACEHOLDER_USER: False` on `.env.example`.
- **Root Cause:** Credentials were initially entered into `.env.example` instead of copying `.env.example` to `.env`.
- **Solution Applied:** Paused without overwriting user edits and alerted the user to move credentials to gitignored `.env` and restore placeholders in `.env.example`. User created `.env` and restored `.env.example` placeholders (`EXAMPLE_HAS_PLACEHOLDERS: True`).
- **Status:** Resolved.

### Issue 9: MySQL authentication blocked inside sandbox (`errno=2003 (10013)`)
- **Step:** Running `verify_phase1_db.py` in Standard Sandbox Mode.
- **Observed Error:** `MYSQL_CONNECT_ERROR errno=2003 msg=Can't connect to MySQL server on 'localhost:3306' (10013)`.
- **Root Cause:** Standard sandbox blocks local TCP socket connections to `localhost:3306`.
- **Solution Applied:** Ran database verification script outside the sandbox (`BypassSandbox: true`). Authentication against MySQL `8.0.46` succeeded (`AUTH_OK`).
- **Status:** Resolved.

### Issue 10: `mysql-connector-python 26.10.0` `CMySQLCursor.execute(..., multi=True)` `TypeError` & `get_server_info()` deprecation
- **Step:** Executing multi-statement `sql/schema.sql` via `mysql-connector-python 26.10.0`.
- **Observed Error / Warning:**
  1. `DeprecationWarning: Call to deprecated function get_server_info. Reason: The property counterpart 'server_info' should be used instead.`
  2. `TypeError: CMySQLCursor.execute() got an unexpected keyword argument 'multi'`
- **Root Cause:** In `mysql-connector-python 26.10.0`, `CMySQLCursor.execute` does not accept `multi=True`, and `get_server_info()` is deprecated in favor of `conn.server_info`.
- **Solution Applied:** Stripped `--` comment lines, split `sql/schema.sql` on `;`, executed each SQL statement individually with `cursor.execute(stmt)`, and switched to `conn.server_info`. All 9 DDL statements executed cleanly. (Carry this pattern into Phase 2 `db.py`.)
- **Status:** Resolved.

---

## 2026-12-08 — Phase 2: Modular Python ETL Pipeline

### Issue 11: Pandas converted Python `None` in nullable columns to `NaN` / `NaT`
- **Step:** Running `pytest` on `test_sample_web_events_and_crm_leads_pipeline_counts`.
- **Observed Error:** `AssertionError: assert nan is None` when checking `campaign_id` on organic web event `EVT-1004` inside the validated DataFrame.
- **Root Cause:** Constructing a `pd.DataFrame` from row dictionaries with mixed string/date values and `None` coerces `None` into `numpy.nan` or `pd.NaT`, which `mysql-connector-python` would reject on insert rather than binding SQL `NULL`.
- **Solution Applied:** Added `_none_if_na()` in `src/marketing_pulse/transform.py` to convert `pd.isna(...)` values back to Python `None` and `pd.Timestamp` to `datetime` before `executemany` upserts. Verified with `pytest` (`5 passed`) and two live MySQL `run_etl.py` executions.
- **Status:** Resolved.

### Issue 12: Live ETL execution blocked in sandboxed terminal (`MySQL error 2003 (10013)`)
- **Step:** Executing `.\.venv\Scripts\python.exe run_etl.py` in Standard Sandbox Mode.
- **Observed Error:** `RuntimeError: MySQL error 2003: Can't connect to MySQL server on 'localhost:3306' (10013)` (with sanitized error message masking credentials).
- **Root Cause:** Standard sandbox blocks localhost TCP socket connections to port `3306`.
- **Solution Applied:** Executed `run_etl.py` outside the sandbox (`BypassSandbox: true`). Both consecutive ETL runs succeeded (`PARTIAL_SUCCESS`, `loaded=61`, idempotent table counts verified in MySQL).
- **Status:** Resolved (known sandbox constraint).

---

## 2026-12-08 — Phase 3: SQL Analytics Views & Verification

### Issue 13: Ambiguous `campaign_id` in ad-hoc inspection query & `DbConfig.password` visible in pytest local traceback
- **Step:** Inspecting loaded MySQL campaigns and running `tests/test_sql_analytics.py` inside the sandbox (which raised `WinError 10013`).
- **Observed Behavior:**
  1. Ad-hoc inspection query failed with `IntegrityError 1052: Column 'campaign_id' in field list is ambiguous` before qualifying `c.campaign_id`.
  2. When `tests/test_sql_analytics.py` failed inside the sandbox due to `WinError 10013`, pytest's default traceback displayed `DbConfig(..., password=...)` in the local frame dump.
- **Root Cause:** `DbConfig` dataclass used default `repr=True` for `password`.
- **Solution Applied:**
  1. Qualified all column references in `sql/analytics.sql` and pre-aggregated fact CTEs cleanly.
  2. Updated `DbConfig.password` in `src/marketing_pulse/config.py` to `field(repr=False)` so passwords are never printed in tracebacks or logs.
  3. Re-ran full `pytest -v` outside the sandbox (`BypassSandbox: true`); all `11` tests passed (`11 passed in 0.67s`).
- **Status:** Resolved.

---

## 2026-12-08 — Phase 4: FastAPI REST API

### Issue 14: `StarletteDeprecationWarning` on `httpx` inside `TestClient`
- **Step:** Running `pytest -v` on `tests/test_api.py` with `starlette==1.10.0` and `httpx==0.29.0`.
- **Observed Warning:** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
- **Root Cause:** `starlette 1.10.0` emits a deprecation notice when using `httpx` (`0.29.0`) rather than `httpx2` for `TestClient`.
- **Impact & Mitigation:** Does not affect production FastAPI/Uvicorn serving or test execution (`26 passed in 1.80s`). Noted as a non-blocking test-client dependency warning.
- **Status:** Logged (non-blocking).

---

## 2026-12-08 — Phase 5: React Frontend Integration

### Issue 15: Automated Chrome DevTools browser verification blocked (`DevToolsActivePort` ENOENT)
- **Step:** Running automated Chrome verification against `http://127.0.0.1:5173/`.
- **Observed Error:** `Could not find DevToolsActivePort for chrome at C:\Users\ayush\AppData\Local\Google\Chrome\User Data\DevToolsActivePort (ENOENT)`.
- **Root Cause:** Local Chrome browser was not launched with remote debugging enabled (`chrome://inspect/#remote-debugging`).
- **Mitigation & Verification:** Verified `vite build` (`✓ 2036 modules transformed`), `pytest -v` (`26 passed`), live Vite HTTP `200` on `/` and `/src/services/analyticsService.js`, and live `httpx` CORS + response checks across all `/api/v1/*` endpoints including filters, empty states, and server-side pagination. Live browser click-through remains pending manual inspection at `http://127.0.0.1:5173/`.
- **Status:** Partially verified (automated HTTP/CORS/build passed; live Chrome DOM click-through requires manual browser check).

---

## 2026-12-08 — Authentication & Session Security Integration

### Issue 16: `email-validator` rejected `.local` special-use TLD during tests
- **Step:** Initial execution of `tests/test_auth.py` and `tests/test_api.py` using `@mp-auth-test.local` test addresses.
- **Observed Error:** HTTP `422 Unprocessable Entity` from Pydantic `EmailStr` validation (`email-validator==2.4.0`).
- **Root Cause:** `email-validator` enforces RFC special-use domain checks and rejects `.local` domains as non-deliverable.
- **Solution Applied:** Updated test fixtures to use the IANA-reserved `@example.com` domain (and avoided `"smtp.example.com"` in mocked SMTP env tests because `load_smtp_config()` explicitly treats `"smtp.example.com"` as an unconfigured placeholder). Re-ran full `pytest -v`; all `42` tests passed.
- **Status:** Resolved.

### Issue 17: Shared `ip:testclient` counter triggered `429` one iteration early in rate-limit test
- **Step:** Running `test_login_rate_limiting_and_generic_401` right after testing an unknown email from `TestClient`.
- **Observed Behavior:** The 5th loop failure on `test_email` returned `429` instead of `401` because both `(ip, email)` and `ip` shared a `max_attempts = 5` limit.
- **Solution Applied:** Kept the strict `5`-attempt window on `(client_ip, email)` while giving the broader `ip` bucket a `20`-attempt ceiling so a single user mistyping does not lock out other users sharing an IP.
- **Status:** Resolved.

---

## 2026-12-08 — Profile Dropdown, Sticky Navigation & Dark/Light Theme UX Improvements

### Issue 18: Fixed `.topbar` height & hardcoded dark hex colors broke multi-row wrapping and light-mode contrast
- **Step:** Inspecting `frontend/src/styles/dashboard.css` and `frontend/src/components/chartTheme.js` for light-theme support and topbar stickiness.
- **Observed Issues:**
  1. `.topbar` used fixed `height: var(--topbar-height)` (`64px`) and hardcoded `rgba(11, 15, 25, 0.9)`, clipping wrapped controls at intermediate widths and staying dark even under a light theme.
  2. `dashboard.css` contained hardcoded light-on-dark hex values (`#a5b4fc`, `#34d399`, `#fbbf24`, `#fb7185`, `#fecdd3`, `#a7f3d0`, `#cbd5e1`), and `chartTheme.js` exported static dark Recharts grid/tick/tooltip constants.
- **Solution Applied:** Converted `.topbar` to `min-height: var(--topbar-height); height: auto; background: var(--bg-topbar);`, moved all semantic colors to CSS variables across `:root, [data-theme="dark"]` and `[data-theme="light"]` in `tokens.css`, added a dynamic `useChartTheme()` hook in `chartTheme.js` consumed by all 8 dashboard pages, and added `.sticky-filter-bar` to `CampaignsPage.jsx` so campaign search stays visible on desktop while scrolling.
- **Status:** Resolved (`vite build` passed across `2044` modules; live Vite/FastAPI HTTP probes passed; visual DOM click-through pending user Chrome inspection because local Chrome remote debugging was unavailable per Issue 15).

### Issue 19: Topbar scrolled out of view when `.app-shell` stretched to full document height
- **Step:** Testing vertical scrolling behavior with `.topbar` inside `.main-area` under `.app-shell { min-height: 100vh }`.
- **Root Cause:** Relying on `position: sticky; top: 0` on `.topbar` inside a document-scrolling flex shell allowed `.topbar` to scroll out of view and risked height mismatch with `.sticky-filter-bar` (`top: var(--topbar-height)`) when `.topbar` wrapped. Also found duplicate `id="change-password"` on the User Profile card in `ProfilePage.jsx` from an earlier multi-match edit.
- **Solution Applied:**
  1. Made `.app-shell` a viewport-locked flex shell (`height: 100vh; height: 100dvh; overflow: hidden`), `.main-area` a fixed-height column flex container (`height: 100%; overflow: hidden`), `.topbar` a non-shrinking sibling header (`flex-shrink: 0; position: relative; z-index: 30`), and `<main className="page-content">` the dedicated vertical scroll container (`flex: 1; min-height: 0; position: relative; z-index: 1; overflow-y: auto; overflow-x: hidden; overscroll-behavior: contain`).
  2. Reset `pageContentRef.current.scrollTop = 0` in `Layout.jsx` when switching routes without a hash, changed `.sticky-filter-bar` to `top: 0` inside `.page-content` (flush below `.topbar` at any wrapped height), capped `.profile-dropdown` width with `max-width: calc(100vw - 24px)`, and removed the duplicate `id="change-password"` / `ref` from the first card in `ProfilePage.jsx`.
- **Status:** Resolved (`vite build` passed cleanly after all edits).

### Issue 20: Headless Chrome verification revealed a `20px` sticky peek-through gap and topbar pill wrapping at `1280px` / `375px`
- **Step:** Running automated headless Chrome CDP bounding-rect checks across all 8 dashboard routes (`/`, `/campaigns`, `/accounts`, `/leads`, `/channels`, `/funnel`, `/pipeline`, `/data-quality`) in dark and light themes (`1280x720` and `375x812`).
- **Observed Issues:**
  1. `.page-content` `padding-top: 20px` caused `.filter-bar` (`position: sticky; top: 0`) to stick `20px` below `.topbar` (`fbTop: 123` vs `tbBottom: 103`), leaving a `20px` strip where scrolled KPI cards peeked above `.filter-bar` on `/accounts`.
  2. `.freshness-pill` caused `.topbar` to wrap to `103px` at `1280px` desktop and contributed to `232px` wrapping at `375px` mobile.
- **Solution Applied:**
  1. Moved `.page-content` top spacing from `padding-top: 20px` to `.page-content > :first-child { margin-top: 20px; }` (`14px` on mobile) and added `box-shadow: 0 -2px 0 0 var(--bg-app), var(--shadow-sticky)` to `.filter-bar` so `.filter-bar` sticks flush at `fbTop === tbBottom` (`64px`) with zero gap.
  2. Hid `.freshness-pill` below `1380px` and both `.demo-pill, .freshness-pill` below `767px` (keeping `API CONNECTED` + Global Date Range + theme toggle + profile dropdown visible).
- **Status:** Resolved (re-verified in headless Chrome across all 8 routes in dark & light themes: `tbTop=0`, `tbBottom=64`, `fbTop=64` on every page, KPI cards & banners scrolled cleanly upward; mobile `375x812` verified `tbBottom=145`, `.filter-bar` `static`).

---

## 2026-12-08 — MarketIQ Rebranding Completion & Theme Persistence Fix

### Issue 21: Light theme could revert to Dark on reload & sidebar/auth pages still displayed `"Marketing Pulse"`
- **Step:** Auditing `ThemeContext.jsx`, `frontend/index.html`, and visible brand labels across `frontend/src/`.
- **Root Causes:**
  1. `ThemeContext.jsx` checked `document.documentElement.getAttribute('data-theme')` *before* `localStorage.getItem('mp_theme')` while `frontend/index.html` hardcoded `data-theme="dark"` on `<html>`, allowing initialization/effect paths to reset a saved `'light'` preference back to `'dark'`.
  2. Visible frontend copy and `Activity` icons across `Sidebar.jsx`, `Topbar.jsx`, `Layout.jsx`, `ProtectedRoute.jsx`, `LoginPage.jsx`, `SignupPage.jsx`, `index.html`, `useApiQuery.js`, and `analyticsService.js` still displayed `"Marketing Pulse"`.
- **Solution Applied:**
  1. Removed hardcoded `data-theme="dark"` from `<html>` in `frontend/index.html`, updated the pre-render `<script>` to apply `mp_theme` from `localStorage` (defaulting DOM to `'dark'` only when unset without mutating `localStorage`), and updated `ThemeContext.jsx` (`readStoredTheme()`, `useLayoutEffect`, and synchronous persistence in `setTheme`/`toggleTheme`) so `localStorage.getItem('mp_theme')` is authoritative on initialization and toggle.
  2. Created standalone SVG component `MarketIQLogo.jsx` + `frontend/public/favicon.svg` (ascending bars + orbit pulse curve over a blue/indigo/cyan rounded-square badge) and updated all visible frontend branding to **MarketIQ** (`B2B Marketing Intelligence` / `B2B Marketing Intelligence & Analytics Platform`).
- **Status:** Resolved (`vite build` passed `2045` modules, `pytest -v` passed `42`, and headless Chrome confirmed Light/Dark persistence across `Page.reload()`, route navigation, logout, and login).

---

## 2026-12-09 — Option 5 Redesign (Stage 1 & Stage 2)

### Issue 22: Topbar subtitle caused `1280px` wrap & funnel stage `pct_of_top` field name mismatch
- **Steps:**
  1. Inspecting Stage 1 `Marketing Command Center` topbar at `1280x720` in headless Chrome.
  2. Inspecting Stage 2 `FunnelTrapezoidPanel` stage percentages in headless Chrome.
- **Observed Issues:**
  1. Unconstrained breadcrumb+subtitle pushed `.topbar-right` onto a second row (`tbHeight: 97px`) at `1280px`.
  2. `FunnelTrapezoidPanel` read `stage.pct_of_top_of_funnel`, whereas `/api/v1/funnel` returns `stage.pct_of_top`, causing stages to display `N/A` instead of `100%`, `93%`, `79%`, `64%`, `50%`.
- **Solution Applied:**
  1. Constrained `.topbar-left` (`flex: 1; min-width: 200px` with ellipsis truncation) and compact topbar pills so `.topbar` fits cleanly in a single `68px` row at `1280px` (`tbBottom: 68, fbTop: 68`).
  2. Updated `FunnelTrapezoidPanel` to read `stage.pct_of_top` cleanly matching `queries.py` line 943.
- **Status:** Resolved (re-verified in headless Chrome across dark/light themes and desktop/tablet/mobile breakpoints).
