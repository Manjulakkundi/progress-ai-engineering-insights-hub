# Milestone 2 Implementation Plan — Real Database Integration, Ingestion & Live Analytics

## 1. Findings from Existing Project Inspection

During inspection of the Milestone 1 codebase (`README.md`, `docs/`, `database/`, `backend/`, `frontend/`), the baseline tests (`17 passed`) and frontend build (`vite build`) succeeded, and the following gaps and issues were identified:

1. **Invalid Non-Hex UUIDs in `database/seed/001_demo_seed.sql`:**
   - Seed IDs such as `p1111111-...`, `r1111111-...`, and `d1111111-...` contain non-hexadecimal letters (`p`, `r`, `d`), which PostgreSQL rejects as invalid `UUID` syntax.
   - **Fix:** Create a safe corrective migration (`database/migrations/003_milestone2_pipeline_and_fixes.sql`) and fix `database/seed/001_demo_seed.sql` (or provide a clean corrective seed script `002_valid_demo_seed.sql` plus fixed UUIDs) so SQL execution in Supabase succeeds cleanly.
2. **Missing Pipeline Error & Deduplication Columns in Schema:**
   - `raw_data` needs `processing_status` and `processing_error` so raw records remain persisted even if individual normalization steps fail.
   - `processed_data` needs a unique deduplication constraint (`uq_processed_raw_metric`) so retrying ingestion or reprocessing raw records never creates duplicate processed rows.
   - `ingestion_runs` needs `batch_id` and `provider_results` (`JSONB`) to track multi-provider runs and per-provider success/failure independently.
   - `user_roles` in `002_rls_policies.sql` had RLS enabled without a `SELECT` policy, and `SECURITY DEFINER` helper functions lacked `SET search_path = public`.
3. **Database Driver & Real PostgreSQL Repository Missing:**
   - `backend/app/storage/repository.py` only had `InMemoryDemoRepository`. Milestone 2 adds a parameterized `PostgresRepository` using `DATABASE_URL` with connection pooling/timeouts and graceful fallback/error handling.
4. **Collectors Need Pagination, Richer Fields & Resilience:**
   - GitHub, Hugging Face, and Stack Exchange collectors only fetched single-target lookups without pagination, full validation, missing-field tolerance, or richer engineering/AI/Q&A fields.
5. **Ingestion Orchestration Service Missing:**
   - No service existed to create an `ingestion_run`, execute all 3 providers independently (isolating failures), persist `raw_data`, normalize records, persist `processed_data`, record processing errors, and update `data_providers` + `ingestion_runs`.
6. **API Endpoints & Admin-Only Trigger:**
   - Milestone 2 specifies `/api/health`, `/api/dashboard/summary`, `/api/dashboard/provider-stats`, `/api/dashboard/trends`, `/api/dashboard/recent-records`, `/api/providers/status`, `/api/ingestion/runs`, `POST /api/ingestion/trigger` (Admin-only!), and paginated `/api/records`. Existing `/api/v1/*` routes will be preserved for compatibility.
7. **Environment Configuration Missing:**
   - No `.env` or `backend/.env` file is currently present locally; live Supabase database & Google OAuth verification will require the user to supply credentials in `.env` and execute migrations in Supabase SQL Editor.

---

## 2. Step-by-Step Implementation Plan

### Step 1: Database Corrective Migration & Seed Fix (`database/`)
- Add `database/migrations/003_milestone2_pipeline_and_fixes.sql`:
  - Add `processing_status` and `processing_error` columns to `raw_data`.
  - Add `uq_processed_raw_metric` unique index on `processed_data (raw_data_id, metric_name, entity_key)` to prevent duplicate processed rows on retry.
  - Add `batch_id` and `provider_results` to `ingestion_runs`, allow `provider_id` nullable for multi-provider parent runs (or per-provider runs grouped by `batch_id`), and index `batch_id`.
  - Fix `002_rls_policies.sql` gaps safely in `003_...`: add `SELECT` policy on `user_roles`, `SELECT` policy on `data_providers`, and `SET search_path = public` on `is_app_admin()` and `current_user_org_id()`.
  - Add `001_demo_seed.sql` valid hex UUID fix (plus `002_milestone2_seed_providers.sql` ensuring `data_providers` rows exist without demo metrics if user wants clean production seed).

### Step 2: Supabase PostgreSQL Connection & Repository Layer (`backend/app/storage/`)
- Add PostgreSQL driver (`psycopg[binary]` or `pg8000` verified on Python 3.14) and connection manager (`backend/app/storage/database.py`) with timeouts, parameterized queries, and structured error logging.
- Implement `PostgresRepository(DataRepository)` supporting:
  - `get_user_by_id`, `list_organisations`, `list_teams`, `list_provider_statuses`
  - `create_ingestion_run`, `update_ingestion_run`, `list_ingestion_runs`
  - `save_raw_record` (idempotent on `uq_raw_data_dedup`), `mark_raw_processing_result`
  - `save_processed_metrics` (idempotent on `uq_processed_raw_metric`)
  - Dashboard aggregations (`get_dashboard_summary`, `get_provider_stats`, `get_trends`, `list_processed_records` with pagination, date range, provider, and search filters)
- Never expose `SUPABASE_SERVICE_ROLE_KEY` to frontend; select `PostgresRepository` whenever `DATABASE_URL` is configured, and clearly fail if DB is unreachable (never silently fake production data).

### Step 3: Upgrade All Three Data Collectors (`backend/app/collectors/`)
- **GitHubCollector**: Public search/repo & activity endpoints (`/search/repositories` + `/repos/{owner}/{repo}`), stars, forks, open issues, language, pushed/updated timestamps, pagination (`per_page`, `page`), rate-limit header handling, timeouts, validation.
- **HuggingFaceCollector**: `/api/models` with sort/limit/pagination (`downloads`, `likes`, `pipeline_tag`, `library_name`, `lastModified`, `tags`), validation, missing-field defaults.
- **StackExchangeCollector**: `/2.3/questions` & `/2.3/tags/{tag}/info` with AI/dev tags, scores, view counts, answer counts, creation timestamps, pagination (`page`, `pagesize`, `has_more`), `backoff` compliance, quota safety.

### Step 4: Raw-to-Processed Normalization & Ingestion Service (`backend/app/processing/` & `backend/app/services/`)
- Upgrade `normalizer.py` to normalize multi-item paginated responses (repos, models, questions) into UTC-normalized `ProcessedMetric` items, raising structured per-record `NormalizationError`s on invalid types/missing keys without discarding `raw_data`.
- Create `IngestionService` (`backend/app/services/ingestion_service.py`) that creates an ingestion run, runs all 3 collectors independently, stores raw responses, normalizes & saves processed rows, records per-provider success/failure & error details, updates `data_providers.status` & `last_refresh_at`, and completes the run (`completed`, `partial`, or `failed`).

### Step 5: Backend API & Authentication/RBAC (`backend/app/api/` & `backend/app/auth/`)
- Implement all Milestone 2 `/api/*` endpoints (`/api/health`, `/api/dashboard/summary`, `/api/dashboard/provider-stats`, `/api/dashboard/trends`, `/api/dashboard/recent-records`, `/api/providers/status`, `/api/ingestion/runs`, `POST /api/ingestion/trigger`, `/api/records`) while keeping `/api/v1/*` backward-compatible.
- Enforce **Admin-only** `POST /api/ingestion/trigger`.
- Implement Supabase JWT verification (HS256 secret or JWKS/ES256 support) and strict production guard (`APP_ENV != "development"` or `ENABLE_DEMO_SEED_FALLBACK=false` strictly rejects demo headers).

### Step 6: Frontend Live API Integration & Visualizations (`frontend/`)
- Connect dashboard to `/api/dashboard/*`, `/api/providers/status`, `/api/ingestion/runs`, `/api/records`, and `/api/ingestion/trigger`.
- Add Supabase Auth client integration structure (Google OAuth login button + session token forwarding when `VITE_SUPABASE_URL` & `VITE_SUPABASE_ANON_KEY` are configured, plus clear config notice when unconfigured and dev-only demo switcher gated behind `import.meta.env.DEV`).
- Add KPI cards, Recharts provider distribution chart + historical trends chart, recent ingestion runs table, searchable/paginated records table, date range filter, provider filter, loading/empty/error states with retry button.

### Step 7: Automated Tests & Documentation
- Expand `pytest` suite covering all Milestone 2 cases (collectors, pagination, missing/invalid fields, normalization, dedup, raw/processed persistence, provider/partial/DB failures, aggregation endpoints, JWT auth, RBAC, org/team isolation, unauthorized trigger).
- Update `README.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `REQUIREMENTS_CHECKLIST.md`, `AI_WORKING_LOG.md`, and create `docs/MILESTONE_2_IMPLEMENTATION.md`, `docs/API_DOCUMENTATION.md`, `docs/SUPABASE_SETUP.md`, and `docs/MILESTONE_2_REPORT.md`.
