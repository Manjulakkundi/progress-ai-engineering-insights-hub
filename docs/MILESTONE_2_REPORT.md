# Milestone 2 Completion Report

**Project:** AI Engineering Insights Hub  
**Date:** 2026-12-17  
**Scope:** Real Database Integration, Multi-Provider Ingestion Pipeline & Live Analytics Dashboard (no cloud deployment / Milestone 3+ work started)

---

## 1. Features Implemented

- **Supabase PostgreSQL Repository (`psycopg[binary,pool]`):**
  - Bounded connection pool with `connect_timeout` and PostgreSQL `statement_timeout` (`backend/app/storage/database.py`).
  - Strictly parameterized `PostgresRepository` (`backend/app/storage/postgres_repository.py`) implementing raw/processed persistence, idempotent deduplication, ingestion run tracking, dashboard KPIs, provider statistics, UTC daily trend aggregations, and paginated search.
  - Graceful `503 Service Unavailable` error handling for `DatabaseError` and `connected: false` reporting on `/api/health`.
- **Three Independent Public Data Collectors (`backend/app/collectors/`):**
  - `GitHubCollector`: Paginated `/search/repositories` + `/repos/{owner}/{repo}` with rate-limit header handling, timeouts, validation, and deduplication.
  - `HuggingFaceCollector`: `/api/models` (sorted by downloads) + `/api/models/{id}` with compact raw payload extraction, `429` handling, and validation.
  - `StackExchangeCollector`: Paginated `/2.3/questions` + `/2.3/tags/{tag}/info` with `backoff` logging, `error_id` envelope handling, and HTTP error handling.
- **Data Cleaning, UTC Normalization & Ingestion Orchestration:**
  - `normalize_collected_record` + `parse_utc_timestamp` (`backend/app/processing/normalizer.py`) normalize ISO-8601 and epoch timestamps to UTC, tolerate missing optional fields, and raise `NormalizationError` on invalid types/negatives.
  - `IngestionService` (`backend/app/services/ingestion_service.py`) creates an `ingestion_runs` entry, executes all 3 providers independently (isolating provider failures), persists `raw_data` even if individual normalization fails (recording `processing_status='failed'` + `processing_error`), saves deduplicated `processed_data`, updates `data_providers` health, and finalizes run status (`completed`, `partial`, or `failed`).
- **Backend REST API & Auth/RBAC:**
  - Added `/api/health`, `/api/dashboard/summary`, `/api/dashboard/provider-stats`, `/api/dashboard/trends`, `/api/dashboard/recent-records`, `/api/providers/status`, `/api/ingestion/runs`, `POST /api/ingestion/trigger` (**Admin-only**), `/api/records` (paginated + search + date range), `/api/me`, `/api/organisations`, and `/api/teams`.
  - Implemented HS256 & JWKS Supabase JWT verification in `backend/app/auth/dependencies.py`; production mode strictly rejects `X-Demo-Persona` headers (`401 Unauthorized`).
- **Connected React + Recharts Dashboard (`frontend/`):**
  - Wired all KPI cards, Recharts provider distribution bar chart, Recharts UTC daily trend line chart, provider status panel, Admin-only ingestion trigger buttons, Manager/Admin ingestion runs audit table, and searchable/date-filtered/paginated records table to live FastAPI endpoints.
  - Added loading, empty, and error states with a **Retry** button, plus Supabase Google OAuth integration structure (`frontend/src/services/supabaseAuth.js`).

---

## 2. Files Created or Modified

**Created:**
- `database/migrations/003_milestone2_pipeline_and_fixes.sql`
- `database/seed/002_production_bootstrap.sql`
- `backend/app/storage/database.py`
- `backend/app/storage/postgres_repository.py`
- `backend/app/services/__init__.py`
- `backend/app/services/ingestion_service.py`
- `backend/app/api/v1/routes_dashboard.py`
- `backend/tests/test_ingestion_pipeline.py`
- `backend/tests/test_postgres_repo.py`
- `frontend/src/services/supabaseAuth.js`
- `frontend/src/components/IngestionRunsPanel.jsx`
- `docs/MILESTONE_2_PLAN.md`
- `docs/MILESTONE_2_IMPLEMENTATION.md`
- `docs/API_DOCUMENTATION.md`
- `docs/SUPABASE_SETUP.md`
- `docs/MILESTONE_2_REPORT.md`

**Modified:**
- `.env.example`, `README.md`, `backend/requirements.txt`, `database/seed/001_demo_seed.sql`
- `backend/app/core/config.py`, `backend/app/auth/dependencies.py`, `backend/app/main.py`
- `backend/app/collectors/{base,github_collector,huggingface_collector,stackexchange_collector}.py`
- `backend/app/processing/normalizer.py`, `backend/app/storage/repository.py`
- `backend/app/api/v1/{schemas,routes_health,routes_insights}.py`
- `backend/tests/{test_api_starter,test_collectors,test_processing,test_rbac}.py`
- `frontend/src/{App.jsx,services/apiClient.js,styles/dashboard.css}`
- `frontend/src/components/{KpiCards,AnalyticsCharts,ProviderStatusPanel,MetricsTable}.jsx`
- `docs/{ARCHITECTURE,DATABASE_SCHEMA,REQUIREMENTS_CHECKLIST,AI_WORKING_LOG}.md`

---

## 3. Database Changes

- Added corrective migration `database/migrations/003_milestone2_pipeline_and_fixes.sql`:
  - `raw_data`: added `processing_status`, `processing_error`, and `idx_raw_data_processing_status`.
  - `processed_data`: added `uq_processed_raw_metric (raw_data_id, metric_name, entity_key)` to block duplicate inserts on retries.
  - `ingestion_runs`: allowed nullable `provider_id` for multi-provider runs and added `batch_id` + `provider_results` (`JSONB`).
  - `002_rls_policies.sql` fixes: added `SET search_path = public` to `SECURITY DEFINER` helpers and added missing `SELECT` policies on `user_roles` and `data_providers`.
- Fixed non-hex UUIDs (`p111...`, `r111...`, `d111...` -> `e111...`, `f111...`, `c111...`) in `database/seed/001_demo_seed.sql`.
- Added `database/seed/002_production_bootstrap.sql` for clean non-demo provider/tenant initialization.

---

## 4. Tests Executed and Actual Results

- **Backend Pytest Suite:** Ran `.\.venv\Scripts\python.exe -m pytest -v` in `backend/`
  - **Result:** **27 passed, 0 failed** in `3.02s` (with 1 Starlette `httpx` deprecation warning).
  - Covers mocked GitHub/Hugging Face/Stack Exchange collectors, pagination, timeouts, rate limits, UTC normalization, missing/invalid fields, duplicate handling, provider/partial/DB connection failures, parameterized `PostgresRepository` queries, dashboard aggregations, pagination, HS256 JWT validation, Admin/Manager/Member RBAC, and org/team isolation.
- **Secret Scan:** Scanned all tracked/source files (excluding `.venv`, `node_modules`, `dist`, `.git`) — **0 real secrets found** (only the `<password>` placeholder string in `docs/SUPABASE_SETUP.md`).

---

## 5. Frontend Build Results

- Ran `node .\node_modules\vite\bin\vite.js build` in `frontend/`:
  - **Result:** **Succeeded in 7.59s** (`✓ 453 modules transformed`, output `dist/index.html` 0.42 kB, `dist/assets/index-EIozCt35.css` 10.61 kB, `dist/assets/index-gfKk7OQP.js` 654.47 kB).
- *Environment Note:* Running `npm.cmd run build` failed with `ENOSPC` because drive `C:` currently has `0` bytes free when `npm` tries to write debug logs under `C:\Users\Manjunath L\AppData\Local\npm-cache\_logs`. Invoking Vite directly via `node .\node_modules\vite\bin\vite.js build` succeeded cleanly on drive `E:`.

---

## 6. Features Requiring Manual Configuration (Not Yet Live-Verified)

Because `.env` / `backend/.env` and Supabase credentials are not present in this workspace:
1. **Live Supabase PostgreSQL Connection & Migrations:** Migrations `001`–`003` and `PostgresRepository` have been verified via unit tests and SQL review, **not** yet executed against your live Supabase project.
2. **Live Google Sign-In (Supabase Auth):** Frontend OAuth redirect and backend HS256/JWKS verification are implemented, **not** yet tested against a live Supabase Google OAuth app.
3. **Live External API Ingestion:** All three collectors are tested with mocked HTTP responses; live calls against GitHub, Hugging Face, and Stack Exchange APIs should be triggered once your DB is connected.

---

## 7. Known Bugs and Limitations

1. **Full `C:` Drive Blocks `npm` CLI Logging:** Freeing disk space on `C:` (or pointing `npm_config_cache` / `TEMP` to `E:`) is needed before running `npm` commands normally.
2. **Single-Chunk Bundle Size Warning:** Vite emits a >500 kB chunk warning due to Recharts; route/chart code splitting can be added in Milestone 3 if needed.
3. **3,000-User Load Not Benchmarked:** Architecture and indexes target 3,000 users, but load testing has not been performed.

---

## 8. Exact Manual Steps You Must Perform Next

1. **Free Space on `C:` Drive** so `npm` can write cache/logs without `ENOSPC` (or set `npm_config_cache=E:\npm-cache`).
2. **Apply Supabase SQL Scripts** in **Supabase Dashboard → SQL Editor** in exact order:
   1. `database/migrations/001_initial_schema.sql`
   2. `database/migrations/002_rls_policies.sql`
   3. `database/migrations/003_milestone2_pipeline_and_fixes.sql`
   4. `database/seed/002_production_bootstrap.sql`
3. **Configure Google Sign-In in Supabase** following `docs/SUPABASE_SETUP.md` and insert your Google user UUID as `admin` in `user_profiles` and `user_roles`.
4. **Create `backend/.env` and `frontend/.env`** from `.env.example` with your `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DATABASE_URL`, and optional `GITHUB_TOKEN`.
5. **Verify Live Locally:**
   - Start FastAPI (`uvicorn app.main:app --reload --port 8000`) and confirm `GET /api/health` returns `"database": "supabase_postgresql", "connected": true`.
   - Start React (`npm run dev` or `node .\node_modules\vite\bin\vite.js`), sign in with Google as Admin, and click **Run All Providers** to ingest real GitHub, Hugging Face, and Stack Exchange records into Supabase.
