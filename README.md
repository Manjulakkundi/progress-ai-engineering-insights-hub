# AI Engineering Insights Hub

Enterprise analytics prototype built for the **Progress Software AI Engineering Intern Assignment (2026 Edition)**.

> **Public Data Demonstration Assumption:** This application demonstrates multi-provider engineering and AI ecosystem analytics using **public APIs** (GitHub, Hugging Face, Stack Exchange) and clearly labelled **demonstration seed data**. It does **not** connect to or represent internal Progress Software company data.

---

## 1. Project Overview & Milestone 1 Scope

The **AI Engineering Insights Hub** collects signals from three independent public providers, isolates raw untrusted API payloads from cleaned analytical metrics, enforces role- and tenant-scoped access controls (Organisation, Team, User), and presents insights in a responsive React dashboard.

**Milestone 1 Deliverables Included Here:**
- [Requirement-to-Implementation Checklist](docs/REQUIREMENTS_CHECKLIST.md)
- [System Architecture, RBAC, 3,000-User Scale & Safety Document](docs/ARCHITECTURE.md)
- [Database Schema Proposal](docs/DATABASE_SCHEMA.md), SQL migrations, RLS policies, demo seed data, and JOIN/aggregation queries
- Working FastAPI backend starter (`backend/`) with modular collector, storage, processing, and API layers + unit tests
- Working React + Vite + Recharts frontend starter (`frontend/`)
- `.env.example` (variable names only) and `.gitignore`

---

## 2. Architecture Summary (Built for One Developer)

```
+-------------------------------------------------------------------------+
|                  React + Vite + Recharts SPA (Frontend)                 |
|  Sidebar | Org/Team Filters | KPI Cards | Charts | Explorer | Status    |
+------------------------------------+------------------------------------+
                                     | HTTPS + Bearer JWT (Supabase Auth)
                                     v
+-------------------------------------------------------------------------+
|                FastAPI Modular Monolith (Azure App Service)             |
|  [auth/] JWT + RBAC  ->  [api/v1/] Routes  ->  [storage/] Repository    |
|  [collectors/] GitHub | Hugging Face | Stack Exchange -> [processing/]  |
+------------------------------------+------------------------------------+
                                     | Parameterized SQL + RLS
                                     v
+-------------------------------------------------------------------------+
|             Supabase Managed PostgreSQL + Google Sign-In Auth           |
|  organisations | teams | user_profiles | user_roles | data_providers    |
|  ingestion_runs | raw_data (JSONB) | processed_data (typed metrics)     |
+-------------------------------------------------------------------------+
```

- **Why a modular monolith?** One developer can test, debug, and deploy a single FastAPI service and a static React SPA without maintaining message brokers, Kubernetes clusters, or distributed tracing infrastructure.
- **Independent testability:** `collectors/`, `processing/`, `storage/`, and `api/` have strict boundaries so each layer is unit-tested independently (`backend/tests/`).

---

## 3. Why Supabase PostgreSQL & What We Index

- **Why PostgreSQL:** We need strict relational integrity (`organisations` → `teams` → `user_profiles` → `user_roles`) **and** flexible storage for varying external API JSON payloads (`raw_data.payload` as `JSONB`). Supabase PostgreSQL gives us both ACID relations and `JSONB` in one managed database, plus built-in Google OAuth and Row-Level Security (RLS).
- **Key Indexes (`database/migrations/001_initial_schema.sql`):**
  - `idx_processed_org_team_recorded (organisation_id, team_id, recorded_at DESC)` — keeps org/team dashboard queries fast at 3,000-user scale.
  - `idx_processed_provider_category (provider_id, metric_category, recorded_at DESC)` — accelerates provider chart and table filtering.
  - `idx_processed_dimensions_gin` (`GIN` on `processed_data.dimensions`) — fast tag/language/pipeline filtering.
  - `uq_raw_data_dedup` — prevents duplicate raw payload inserts for identical responses.
  - `idx_user_roles_user_org_team` — keeps per-request RBAC lookups sub-millisecond.
  - `idx_ingestion_runs_provider_latest` — powers instant "Provider Status & Last Data Refresh Time" lookups.

---

## 4. Project Folder Structure

```text
progress-ai-insights-hub/
├── .env.example                          # Environment variable names only (no secrets)
├── .gitignore
├── README.md
├── docs/
│   ├── ARCHITECTURE.md                   # Architecture, 3k-user assumptions, cost, safety, decisions
│   ├── DATABASE_SCHEMA.md                # Relational schema rationale & indexing strategy
│   ├── REQUIREMENTS_CHECKLIST.md         # PDF & prompt requirement-to-implementation checklist
│   └── AI_WORKING_LOG.md                 # Part C AI reflection log (updated across milestones)
├── database/
│   ├── migrations/
│   │   ├── 001_initial_schema.sql        # Tables, FKs, constraints, indexes
│   │   └── 002_rls_policies.sql          # Supabase PostgreSQL Row-Level Security policies
│   ├── seed/
│   │   └── 001_demo_seed.sql             # Clearly labelled demo seed data
│   └── queries/
│       └── analytics_queries.sql         # Multi-table JOIN and aggregation queries
├── backend/
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                       # FastAPI entrypoint, CORS, structured JSON logging
│   │   ├── core/                         # Config (env-only) & JSON logger
│   │   ├── auth/                         # Role models, JWT validator, RBAC dependencies
│   │   ├── collectors/                   # GitHub, Hugging Face, Stack Exchange API clients
│   │   ├── processing/                   # Pure raw-to-processed normalization functions
│   │   ├── storage/                      # Repository abstraction & Milestone 1 demo seed repo
│   │   └── api/v1/                       # Versioned REST endpoints & Pydantic schemas
│   └── tests/                            # Independent tests for collectors, processing, RBAC, API
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx                       # Dashboard shell, filters, role preview, error states
        ├── main.jsx
        ├── services/apiClient.js         # Typed fetch client for FastAPI endpoints
        ├── styles/dashboard.css          # Responsive grid, container-query table, a11y styles
        └── components/                   # Sidebar, KpiCards, AnalyticsCharts, ProviderStatusPanel, MetricsTable
```

---

## 5. How to Run and Verify Locally

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

### Step 1: Configure local environment (optional for M1 demo mode)
Copy `.env.example` to `.env` if you want to override defaults (Milestone 1 defaults run locally with `APP_ENV=development` and `ENABLE_DEMO_SEED_FALLBACK=true` using clearly labelled demo seed data).

### Step 2: Run the FastAPI Backend & Tests
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run independent layer tests (collectors, processing, RBAC, API)
python -m pytest -v

# Start the API server
uvicorn app.main:app --reload --port 8000
```
Verify backend health at `http://127.0.0.1:8000/health` and interactive OpenAPI docs at `http://127.0.0.1:8000/docs`.

### Step 3: Run the React + Vite Frontend
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Use the **Demo Role Preview (RBAC)** dropdown (`Admin`, `Manager`, `Member`) and **Organisation / Team / Provider** filters to verify server-enforced scoping and UI responsiveness.

---

## 6. Known Limitations (Milestone 1)

1. **Starter Data & Auth Harness:** Milestone 1 serves clearly labelled demo seed records from `InMemoryDemoRepository` when Supabase is not connected. Live provider ingestion (Milestone 2), Supabase Postgres persistence + Google OAuth sign-in (Milestone 3), and Azure App Service + GitHub Actions CI/CD (Milestone 4) are intentionally deferred to subsequent milestones.
2. **Demo Role Header:** `X-Demo-Persona` is strictly gated to `APP_ENV=development` and `ENABLE_DEMO_SEED_FALLBACK=true`; when `APP_ENV=production` or fallback is disabled, unauthenticated requests fail with `401 Unauthorized`.
