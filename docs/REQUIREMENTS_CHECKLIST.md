# Requirement-to-Implementation Checklist

> **Scope Note (Milestone 1):** This checklist maps every requirement from the *AI Engineering Intern Assignment, 2026 Edition* (Progress Software — Office of the Chief AI Officer) and the project specification to its architectural plan, code location, and milestone status.
>
> **Important Demonstration Assumption:** All analytics in this hub are derived from **public APIs** (GitHub, Hugging Face, Stack Exchange) and clearly labelled **demo seed data**. No internal Progress Software proprietary data is used.

---

## 1. Core Functional Requirements (PDF Part A & Prompt)

| ID | Requirement | Planned Implementation | Milestone | Status |
|---|---|---|---|---|
| REQ-01 | Collect data from >= 3 independent providers (3 endpoints on 1 provider = 1 source) | Separate collector modules in `backend/app/collectors/`: GitHub (`api.github.com`), Hugging Face (`huggingface.co/api`), Stack Exchange (`api.stackexchange.com/2.3`) | M1-M2 | Implemented & Tested (Mocked HTTP) |
| REQ-02 | Store raw data separately from cleaned/processed data in a shared DB | Separate `raw_data` (immutable JSONB + `processing_status`/`processing_error`) and `processed_data` (normalized typed metrics + `uq_processed_raw_metric`) tables in Supabase PostgreSQL | M1-M2 | Implemented (`PostgresRepository` + SQL migrations) |
| REQ-03 | Present data in a web app with suited views/formats | React + Vite + JavaScript + Recharts dashboard wired to `/api/dashboard/*`, `/api/providers/status`, `/api/ingestion/runs`, `/api/records` (KPIs, bar & trend charts, search, date filters, pagination, retry) | M1-M2 | Implemented & Built |
| REQ-04 | Automate collection, storage, processing, presentation; each independently testable | Layered backend (`collectors/`, `storage/`, `processing/`, `services/ingestion_service.py`, `api/`) with dependency injection and 27 isolated pytest cases | M1-M2 | Implemented & Tested |
| REQ-05 | Relational DB design with schema/migrations, seed data, JOIN & aggregation queries | `database/migrations/001..003`, `database/seed/001..002`, `database/queries/analytics_queries.sql` | M1-M2 | Done (Run in Supabase pending user credentials) |
| REQ-06 | Explain DB choice and indexing strategy in README | Documented in `README.md` and `docs/DATABASE_SCHEMA.md` (why Supabase PostgreSQL + B-tree, composite, unique dedup, and GIN indexes) | M1-M2 | Done |
| REQ-07 | Segment data access and views by organisation, team, and user | `organisation_id`, `team_id`, and `user_id` columns + API filter enforcement + PostgreSQL RLS policies (`002` + `003`) | M1-M2 | Implemented & Tested (API + SQL) |
| REQ-08 | Segment features by role: Admin, Manager, Member | RBAC matrix enforced at FastAPI dependency layer (`backend/app/auth/` — Admin-only `/api/ingestion/trigger`, Admin/Manager `/api/ingestion/runs`) and PostgreSQL RLS | M1-M2 | Implemented & Tested |
| REQ-09 | Integrated sign-in service (Google via Supabase Auth) | Supabase Auth OAuth2 (`frontend/src/services/supabaseAuth.js`) + HS256/JWKS JWT verification in FastAPI `get_current_user` | M2-M3 | Code Ready (Supabase Google OAuth config pending) |
| REQ-10 | Design for 3,000 expected users with stated usage assumptions | Scheduled batch ingestion (not per-user polling), pre-aggregated `processed_data`, indexed queries, pagination, connection pooling; documented in `docs/ARCHITECTURE.md` | M1 | Done in M1 |
| REQ-11 | Suitable for one developer to build, operate, and maintain | Modular FastAPI monolith + Vite SPA + Managed Supabase + Azure App Service PaaS (no microservices/brokers) | M1 | Done in M1 |

---

## 2. Cloud, DevOps & Security Requirements (PDF Ground Rules & Part A)

| ID | Requirement | Planned Implementation | Milestone | Status |
|---|---|---|---|---|
| OPS-01 | Deploy to Azure, AWS, or GCP using >= 1 managed cloud service beyond a VM | Azure App Service (PaaS) + Managed Supabase PostgreSQL + Azure Log Analytics | M4 | Planned |
| OPS-02 | Automate deployments, tests, and secret/dependency scans on every push | GitHub Actions CI/CD: pytest, Vitest/build, `pip-audit` / `npm audit`, secret scanning (`gitleaks`), Azure deploy | M4 | Planned |
| OPS-03 | Cloud-readable structured logs | Python JSON structured logging (`backend/app/core/logging.py`) with `request_id`, `user_id`, `role`, `provider` readable in Azure Log Stream / Log Analytics | M1 (Starter logger) / M4 | Starter Done in M1 |
| SEC-01 | Never commit API keys or secrets; provide `.env.example` | `.gitignore` blocks `.env*`; `.env.example` lists variable names only; pre-commit/CI secret scan | M1 | Done in M1 |
| SEC-02 | Safety note: secret hygiene, input validation, untrusted external data, access control | Pydantic strict request/response schemas, parameterized SQL, external payload size/schema checks, RLS + backend RBAC; documented in `docs/ARCHITECTURE.md` | M1 | Done in M1 |
| SEC-03 | Set cloud budget alert & document monthly cost estimate for 3,000 users | Cost model included in `docs/ARCHITECTURE.md`; Azure Budget Alert configured during M4 deployment | M1 (Estimate) / M4 (Alert) | Estimate Done in M1 |

---

## 3. UI & Dashboard Requirements (User Prompt)

| ID | Requirement | Planned Implementation | Milestone | Status |
|---|---|---|---|---|
| UI-01 | Enterprise analytics layout with sidebar navigation | Collapsible responsive sidebar + top header with role/org context in `frontend/src/components/` | M1 | Done in M1 |
| UI-02 | Overview dashboard with KPI cards | 4 KPI cards (Repositories Tracked, AI Models Indexed, Community Threads, Active Providers) clearly tagged as demo seed metrics in M1 | M1 | Done in M1 |
| UI-03 | Analytics charts (Recharts) | Recharts responsive bar/area charts comparing provider activity over time and by category | M1 | Done in M1 |
| UI-04 | Data tables with proper semantics and responsiveness | Accessible semantic `<table>` with `scope="col"`, sorting/filtering, and mobile horizontal scroll container | M1 | Done in M1 |
| UI-05 | Provider status & last data refresh time | Provider health panel (GitHub, Hugging Face, Stack Exchange) showing status badges and locale-formatted last refresh timestamps | M1 | Done in M1 |
| UI-06 | Organisation and team filters | Interactive Organisation and Team `<select>` filters updating KPIs, charts, and table rows | M1 | Done in M1 |
| UI-07 | Clean typography, consistent spacing, no unnecessary animations | Neutral enterprise slate/blue palette, tabular numeric alignment, responsive CSS grid/flex | M1 | Done in M1 |

---

## 4. Assessment Submission & Documentation Deliverables (PDF Pages 3–4)

| ID | Requirement | Planned Location | Milestone | Status |
|---|---|---|---|---|
| DOC-01 | README with local setup, architecture diagram, DB rationale, limitations | `README.md` | M1 | Done in M1 |
| DOC-02 | Decision log (questions, assumptions, trade-offs, 1-dev rationale) | `docs/ARCHITECTURE.md` (Section 8) | M1 | Done in M1 |
| DOC-03 | Automated tests + >= 10 evaluation cases (including >= 3 failure/weakness cases) | Starter tests in `backend/tests/`; full 10+ evaluation matrix in M2-M4 | M1 (Starter) / M4 | In Progress |
| DOC-04 | Part C: AI working log and reflection (<= 1 page) | `docs/AI_WORKING_LOG.md` (started in M1, finalized before submission) | M1-M4 | Planned |
| DOC-05 | Bonus: IaC (Bicep), response time/cost measurement, extra useful feature | Azure Bicep template + latency benchmark + cross-provider topic correlation view | M4 (Bonus) | Planned |
| DOC-06 | Live deployment (14 days), assessor test accounts, <= 5-min demo video | Deployment checklist & assessor guide | M4 | Planned |
