# AI Engineering Insights Hub

Enterprise analytics prototype built for the **Progress Software AI Engineering Intern Assignment (2026 Edition)**.

> **Public Data Demonstration Assumption:** This application demonstrates multi-provider engineering and AI ecosystem analytics using **public APIs** (GitHub, Hugging Face, Stack Exchange) and clearly labelled **demonstration seed data** (only in explicit development fallback mode). It does **not** connect to or represent internal Progress Software company data.

---

## 1. Project Overview & Current Scope (Milestones 1 & 2)

The **AI Engineering Insights Hub** collects signals from three independent public providers, persists immutable raw payloads separately from cleaned analytical metrics in Supabase PostgreSQL, enforces role- and tenant-scoped access controls (Organisation, Team, User), and presents live insights in a responsive React + Recharts dashboard.

**Documentation Index:**
- [Requirement-to-Implementation Checklist](docs/REQUIREMENTS_CHECKLIST.md)
- [System Architecture, RBAC, 3,000-User Scale & Safety](docs/ARCHITECTURE.md)
- [Database Schema Proposal & Indexing Rationale](docs/DATABASE_SCHEMA.md)
- [Supabase Setup & Migration Guide](docs/SUPABASE_SETUP.md)
- [REST API Documentation](docs/API_DOCUMENTATION.md)
- [Milestone 2 Plan](docs/MILESTONE_2_PLAN.md), [Implementation Summary](docs/MILESTONE_2_IMPLEMENTATION.md), and [Completion Report](docs/MILESTONE_2_REPORT.md)
- [AI Working Log (Part C)](docs/AI_WORKING_LOG.md)

---

## 2. Architecture Summary (Built for One Developer)

```
+-------------------------------------------------------------------------+
|                  React + Vite + Recharts SPA (Frontend)                 |
|  Sidebar | Filters & Search | KPIs | Bar & Trend Charts | Runs | Table  |
+------------------------------------+------------------------------------+
                                     | HTTPS + Bearer JWT (Supabase Auth)
                                     v
+-------------------------------------------------------------------------+
|                FastAPI Modular Monolith (Backend)                       |
|  [auth/] JWT + RBAC -> [api/v1/] /api/dashboard/*, /api/records         |
|  [services/] IngestionService -> [collectors/] GH | HF | SE             |
|  [processing/] UTC Normalizer -> [storage/] PostgresRepository          |
+------------------------------------+------------------------------------+
                                     | Parameterized SQL (psycopg3) + RLS
                                     v
+-------------------------------------------------------------------------+
|             Supabase Managed PostgreSQL + Google Sign-In Auth           |
|  organisations | teams | user_profiles | user_roles | data_providers    |
|  ingestion_runs | raw_data (JSONB) | processed_data (typed metrics)     |
+-------------------------------------------------------------------------+
```

- **Why a modular monolith?** One developer can test, debug, and deploy a single FastAPI service and a static React SPA without maintaining message brokers or microservices.
- **Independent testability:** `collectors/`, `processing/`, `storage/`, `services/`, and `api/` have strict interfaces tested independently in `backend/tests/`.

---

## 3. Why Supabase PostgreSQL & What We Index

- **Why PostgreSQL:** Combines strict relational tenant/RBAC tables (`organisations` → `teams` → `user_profiles` → `user_roles`) with native `JSONB` (`raw_data.payload` and `processed_data.dimensions`) and built-in Supabase Auth + Row-Level Security (RLS).
- **Key Indexes (`database/migrations/001_initial_schema.sql` & `003_milestone2_pipeline_and_fixes.sql`):**
  - `idx_processed_org_team_recorded (organisation_id, team_id, recorded_at DESC)` — accelerates org/team dashboard queries.
  - `idx_processed_provider_category (provider_id, metric_category, recorded_at DESC)` — speeds up provider breakdowns.
  - `idx_processed_dimensions_gin` (`GIN` on `processed_data.dimensions`) — fast tag/language/pipeline filtering.
  - `uq_raw_data_dedup` & `uq_processed_raw_metric` — prevents duplicate raw or processed records on ingestion retries.
  - `idx_user_roles_user_org_team` — sub-millisecond per-request RBAC lookups.
  - `idx_ingestion_runs_provider_latest` & `idx_raw_data_processing_status` — instant provider health and error audit visibility.

---

## 4. Project Folder Structure

```text
progress-ai-insights-hub/
├── .env.example                                  # Variable names only (no secrets)
├── .gitignore
├── README.md
├── docs/                                         # Architecture, DB, API, Supabase & M2 docs
├── database/
│   ├── migrations/
│   │   ├── 001_initial_schema.sql                # Core tables, FKs, constraints, indexes
│   │   ├── 002_rls_policies.sql                  # Row-Level Security policies
│   │   └── 003_milestone2_pipeline_and_fixes.sql # Pipeline error tracking, dedup & RLS fixes
│   ├── seed/
│   │   ├── 001_demo_seed.sql                     # Clearly labelled demo fixtures
│   │   └── 002_production_bootstrap.sql          # Clean providers + default org/teams only
│   └── queries/
│       └── analytics_queries.sql                 # Multi-table JOIN & aggregation queries
├── backend/
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                               # FastAPI entrypoint, CORS, DB error handler, JSON logs
│   │   ├── core/                                 # Env config & structured JSON logging
│   │   ├── auth/                                 # Supabase JWT (HS256/JWKS) & RBAC dependencies
│   │   ├── collectors/                           # GitHub, Hugging Face, Stack Exchange collectors
│   │   ├── processing/                           # UTC normalization & validation
│   │   ├── services/                             # Fault-isolated multi-provider IngestionService
│   │   ├── storage/                              # psycopg3 pool, PostgresRepository, InMemoryDemoRepository
│   │   └── api/v1/                               # /api/health, /api/dashboard/*, /api/records, /api/ingestion/*
│   └── tests/                                    # 27 isolated automated tests
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx                               # Connected dashboard, filters, search, pagination, retry
        ├── services/                             # apiClient.js & supabaseAuth.js
        ├── styles/dashboard.css                  # Responsive grid, container-query table, a11y
        └── components/                           # Sidebar, KpiCards, AnalyticsCharts, ProviderStatusPanel, IngestionRunsPanel, MetricsTable
```

---

## 5. How to Run Locally & Trigger Ingestion

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm
- A Supabase project (optional if testing locally in dev demo fallback mode; required for real PostgreSQL persistence and Google Sign-In)

### Step 1: Configure Supabase, Google OAuth & `.env` (for real database & auth)
1. Follow [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md) to run migrations `001` → `002` → `003` → `004_auth_user_provisioning.sql` and `002_production_bootstrap.sql`.
2. In **Google Cloud Console** and **Supabase Dashboard → Authentication → Providers → Google**, set:
   - Supabase **Site URL**: `http://localhost:5173`
   - Supabase **Redirect URLs**: `http://localhost:5173/**`
3. Create `backend/.env` and `frontend/.env` from [.env.example](.env.example):
   - `frontend/.env` requires `VITE_API_BASE_URL=http://127.0.0.1:8000`, `VITE_SUPABASE_URL`, and `VITE_SUPABASE_ANON_KEY` (never put `SUPABASE_SERVICE_ROLE_KEY` or `DATABASE_URL` in `frontend/.env`).
   - `backend/.env` requires `SUPABASE_URL`, `SUPABASE_JWT_SECRET` (for HS256 projects), `DATABASE_URL`, and `ENABLE_DEMO_SEED_FALLBACK=false` when testing real Google authentication.
4. Newly signed-in Google users are auto-provisioned by `004_auth_user_provisioning.sql` with the `'member'` role in the **Developer Platform** team. Promote test/assessor accounts to `'manager'` or `'admin'` in `public.user_roles` via Supabase SQL Editor.

### Step 2: Run Backend Tests & Server
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run all 27 automated tests (mocked external APIs & DB)
python -m pytest -v

# Start FastAPI
uvicorn app.main:app --reload --port 8000
```
Check health at `http://127.0.0.1:8000/api/health`.

### Step 3: Run the React Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Sign in with Google (when Supabase Auth is configured) as an **Admin** and click **Run All Providers** (or `POST /api/ingestion/trigger`) to collect live data from GitHub, Hugging Face, and Stack Exchange into `raw_data` and `processed_data`.

---

## 6. Known Limitations

1. **Manual Cloud/Env Setup Required for Live DB & Google OAuth:** Because no Supabase credentials or `.env` files are committed in this repository, live PostgreSQL persistence and Google OAuth sign-in require completing [docs/SUPABASE_SETUP.md](docs/SUPABASE_SETUP.md).
2. **Cloud Deployment Pending (Milestone 3/4):** Azure App Service hosting, GitHub Actions CI/CD, and scheduled background ingestion triggers are not yet deployed.
3. **3,000-User Capacity Is Design-Level Only:** Indexing, connection pooling, and decoupled batch ingestion are designed for the 3,000-user target, but load testing has not yet been performed.
