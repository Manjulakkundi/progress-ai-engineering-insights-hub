# AI Engineering Insights Hub

[![CI](https://github.com/Manjulakkundi/progress-ai-engineering-insights-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/Manjulakkundi/progress-ai-engineering-insights-hub/actions/workflows/ci.yml)

**A multi-tenant, role-scoped engineering intelligence platform that aggregates public developer ecosystem signals from GitHub, Hugging Face, and Stack Exchange into an auditable PostgreSQL data pipeline and interactive analytics dashboard.**

Developed as a technical assessment for the **Office of the Chief AI Officer at Progress Software** (*AI Engineering Intern Assignment, 2026 Edition*).

> **Public Data Demonstration Notice:** All analytics, repository metrics, AI model adoption counts, and developer Q&A threads in this application are sourced exclusively from **public APIs** (GitHub, Hugging Face, Stack Exchange) and clearly flagged local development seed fixtures (`is_demo_seed = TRUE`). This system does **not** connect to or represent internal Progress Software proprietary data.

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Key Features](#2-key-features)
- [3. Screenshots](#3-screenshots)
- [4. Technology Stack](#4-technology-stack)
- [5. System Architecture](#5-system-architecture)
- [6. Application Workflow & Failure Isolation](#6-application-workflow--failure-isolation)
- [7. Data Provider Integrations](#7-data-provider-integrations)
- [8. Modular Architecture](#8-modular-architecture)
- [9. Database Design & Row-Level Security](#9-database-design--row-level-security)
- [10. Authentication & Authorization](#10-authentication--authorization)
- [11. Role Permissions Matrix](#11-role-permissions-matrix)
- [12. API Documentation](#12-api-documentation)
- [13. Installation & Local Development (Windows)](#13-installation--local-development-windows)
- [14. Environment Variables](#14-environment-variables)
- [15. Database Setup & Migrations](#15-database-setup--migrations)
- [16. Deployment Architecture (Vercel, Render & Supabase)](#16-deployment-architecture-vercel-render--supabase)
- [17. CI/CD Pipeline](#17-cicd-pipeline)
- [18. Testing Strategy & Verified Results](#18-testing-strategy--verified-results)
- [19. Scalability Considerations (3,000-User Design Target)](#19-scalability-considerations-3000-user-design-target)
- [20. Security Considerations](#20-security-considerations)
- [21. Known Limitations & Gaps](#21-known-limitations--gaps)
- [22. Monitoring, Troubleshooting & Maintenance](#22-monitoring-troubleshooting--maintenance)
- [23. Estimated Monthly Cloud Cost (3,000 Users)](#23-estimated-monthly-cloud-cost-3000-users)
- [24. Project Decisions & Trade-Offs](#24-project-decisions--trade-offs)
- [25. Future Roadmap](#25-future-roadmap)
- [26. Author & Project Information](#26-author--project-information)

---

## 1. Project Overview

Engineering leadership and AI platform teams track fast-moving ecosystems across multiple disconnected sources: source code velocity on GitHub, open-weight model adoption on Hugging Face, and developer friction on Stack Overflow / Stack Exchange. Checking each platform manually provides no unified history, no team-level segmentation, and no audit trail.

**AI Engineering Insights Hub** solves this by decoupling data collection, raw immutable storage, normalization, and role-scoped presentation into a single-developer-maintainable modular monolith:

- **Unified Cross-Provider Ingestion:** Collects live data from three independent external APIs rather than multiple endpoints on one platform.
- **Bronze / Silver Separation:** Preserves untrusted raw external JSON payloads in `raw_data` separately from cleaned, UTC-normalized metrics in `processed_data`.
- **Multi-Tenant & Role-Scoped Access:** Segments dashboards, ingestion history, and trigger controls across **Organisation**, **Team** (e.g., *Applied ML & LLMs* vs. *Developer Platform*), and **User** using both FastAPI RBAC dependencies and PostgreSQL Row-Level Security (RLS).

---

## 2. Key Features

- **Three Independent Public API Collectors:** Paginated, timeout-bounded clients for GitHub (`/search/repositories`, `/repos/{owner}/{repo}`), Hugging Face (`/api/models`), and Stack Exchange (`/2.3/questions`, `/2.3/tags/{tag}/info`).
- **Team-Specific Query Profiles:** Admins can target ingestion to a specific team (`applied-ml` or `dev-platform`), fetching domain-relevant repositories, models, and Q&A tags per team.
- **Fault-Isolated & Idempotent Pipeline:** If one provider fails (rate limit, timeout, HTTP 4xx/5xx), the remaining providers complete and mark the run `partial`. Duplicate raw payloads and processed metrics are safely skipped via SHA-256 hashing and composite unique indexes.
- **Google OAuth + JWT Verification:** Frontend uses `@supabase/supabase-js` with PKCE flow; FastAPI verifies both `ES256`/`RS256` (via Supabase JWKS) and `HS256` tokens and resolves authoritative roles from PostgreSQL.
- **Automatic Least-Privilege Provisioning:** PostgreSQL `AFTER INSERT` trigger on `auth.users` provisions new Google users into the default organisation and `Developer Platform` team with strictly the `member` role and rejects cross-UUID email collisions.
- **Enterprise Analytics Dashboard:** Built with React, Vite, and Recharts featuring live KPI cards, provider distribution bar charts, UTC daily trend line charts, provider health status, Admin-only ingestion triggers, Manager/Admin run history, date/provider/search filters, pagination, and responsive accessible tables.

---

## 3. Screenshots

> *Placeholder section — capture screenshots from your live Vercel / local deployment and save them under `docs/screenshots/` before linking them below.*

| View | Capture Instructions | Placeholder |
|---|---|---|
| **Google Sign-In Gate** | Capture the unauthenticated login screen (`http://localhost:5173` or Vercel URL) showing the **Sign in with Google** button. | `![Login Screen](docs/screenshots/login-screen.png)` *(add file)* |
| **Overview Dashboard (Admin)** | Sign in as Admin, select a team, and capture KPI cards, Recharts distribution & trend charts, and **Provider Health & Sync**. | `![Admin Dashboard](docs/screenshots/admin-overview.png)` *(add file)* |
| **Team Isolation View (Member)** | Sign in as a `Developer Platform` Member showing team-scoped records and disabled/restricted ingestion controls. | `![Member Isolation](docs/screenshots/member-isolation.png)` *(add file)* |
| **Ingestion Audit & Explorer** | Capture the **Recent Ingestion Activity** table alongside the paginated **Processed Analytics Explorer**. | `![Ingestion Runs](docs/screenshots/ingestion-runs.png)` *(add file)* |

---

## 4. Technology Stack

| Layer | Technologies | Version / Details |
|---|---|---|
| **Frontend** | React, Vite, JavaScript (ESM), Recharts | React `^19.0.0`, Vite `^6.0.0`, Recharts `^2.15.0`, `@supabase/supabase-js` |
| **Frontend Testing** | Vitest | `vitest` (`npm test -- --run`) |
| **Backend API & ETL** | Python, FastAPI, Pydantic, pydantic-settings, Requests | Python `3.11+` (tested locally on `3.14.0`), FastAPI `>=0.115.0` |
| **Database Driver** | psycopg3 (`psycopg[binary,pool]`) | `psycopg>=3.2.0` with bounded `ConnectionPool` |
| **Authentication** | Supabase Auth (Google OAuth2 PKCE) + `PyJWT[crypto]` | Verifies `ES256`/`RS256` via JWKS and `HS256` via JWT secret |
| **Database** | Supabase Managed PostgreSQL 15+ | Relational tables + `JSONB` + GIN indexes + Row-Level Security |
| **External Data Providers** | GitHub REST API, Hugging Face Hub API, Stack Exchange API v2.3 | Unauthenticated public endpoints (optional tokens supported) |
| **Backend Testing** | Pytest, FastAPI `TestClient` (`httpx`), `unittest.mock` | `pytest>=8.3.0` |
| **Hosting & CI** | Vercel (Frontend), Render (Backend), Supabase (DB/Auth), GitHub Actions (CI) | CI workflow at [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |

---

## 5. System Architecture

```mermaid
flowchart LR
    subgraph Providers["Public External APIs (Untrusted Input)"]
        GH["GitHub REST API v3"]
        HF["Hugging Face Hub API"]
        SE["Stack Exchange API v2.3"]
    end

    subgraph Frontend["Vercel — React + Vite + Recharts SPA"]
        AUTH_UI["Supabase JS Client (Google PKCE)"]
        UI["Dashboard UI (KPIs, Charts, Filters, Explorer)"]
    end

    subgraph Backend["Render — FastAPI Modular Monolith"]
        JWT["Auth & RBAC Guard (PyJWT + Scope)"]
        API["REST Routers (/api/dashboard/*, /api/records, /api/ingestion/*)"]
        ING["IngestionService (Fault-Isolated Orchestrator)"]
        COL["Collectors (GitHub, Hugging Face, Stack Exchange)"]
        NORM["UTC Normalizer & Validator"]
        REPO["PostgresRepository (psycopg3 Pool)"]
    end

    subgraph Supabase["Supabase Platform"]
        SUPA_AUTH["Supabase Auth (Google OAuth2 + JWKS)"]
        DB[("PostgreSQL 15+\nraw_data | processed_data\norgs | teams | roles | runs")]
    end

    AUTH_UI -->|"Google OAuth PKCE"| SUPA_AUTH
    UI -->|"HTTPS + Bearer JWT"| JWT
    JWT -->|"Verify ES256/RS256 JWKS or HS256"| SUPA_AUTH
    JWT --> API
    API --> REPO
    API -->|"Admin Only POST /api/ingestion/trigger"| ING
    ING --> COL
    GH --> COL
    HF --> COL
    SE --> COL
    COL -->|"Immutable JSONB + SHA-256"| REPO
    COL --> NORM
    NORM -->|"Typed UTC Metrics"| REPO
    REPO -->|"Parameterized SQL + RLS"| DB
```

---

## 6. Application Workflow & Failure Isolation

1. **Trigger (Admin-Only):** An authenticated Admin selects a target team (e.g., `Developer Platform`) in the UI or calls `POST /api/ingestion/trigger`. FastAPI validates that `organisation_id` exists and that `team_id` belongs to that organisation.
2. **Run Initialization:** `IngestionService` creates a row in `ingestion_runs` (`status = 'running'`) with a `batch_id` and resolves the target team's `slug` (`applied-ml` or `dev-platform`) to load team-specific query options.
3. **Independent Collection:** Each selected collector (`github`, `huggingface`, `stackexchange`) executes with a `10s` HTTP timeout.
   - **If a provider fails** (`CollectorError` on rate limit, timeout, `HTTP 422/5xx`, or Stack Exchange `error_id`): `IngestionService` logs the error, sets that provider's status in `data_providers` to `'error'`, records the error under `provider_results[slug]`, and **continues running the remaining providers**.
4. **Raw Persistence (Bronze):** Every fetched payload is hashed with canonical SHA-256 (`CollectedRecord.from_payload`) and inserted into `raw_data` (`ON CONFLICT DO NOTHING` on `uq_raw_data_dedup`).
5. **Cleaning & UTC Normalization:** `normalize_collected_record` validates numeric fields (rejecting booleans/negatives/non-numeric strings) and converts ISO-8601 strings or Unix epochs to UTC `datetime`.
   - **If an individual record fails normalization** (`NormalizationError`): the raw JSON stays persisted in `raw_data` with `processing_status = 'failed'` and `processing_error` populated, while valid records continue processing.
6. **Processed Persistence (Silver/Gold):** Valid `ProcessedMetric` rows are inserted into `processed_data` with `ON CONFLICT (raw_data_id, metric_name, entity_key) DO NOTHING` so retries never duplicate metrics.
7. **Run Finalization & Presentation:** `ingestion_runs` is updated to `completed`, `partial` (if any provider or record failed), or `failed` (if all selected providers failed). The React dashboard queries pre-cleaned `processed_data` via `/api/dashboard/*` and `/api/records`.

---

## 7. Data Provider Integrations

| Provider | Public Endpoints Used | Signals Collected | Team Profiles (`TEAM_PROVIDER_OPTIONS`) | Resilience & Rate-Limit Handling |
|---|---|---|---|---|
| **GitHub REST API** (`github_collector.py`) | `GET /search/repositories`, `GET /repos/{owner}/{repo}` | Repository `full_name`, `stargazers_count`, `forks_count`, `open_issues_count`, `language`, `pushed_at` / `updated_at`, `html_url` | `applied-ml`: `q=topic:llm`<br>`dev-platform`: `q=topic:fastapi` | `10s` timeout, pagination (`per_page=10`, `max_pages=2`), deduplication, detects `403`/`429` `X-RateLimit-Remaining: 0`, extracts GitHub `422` `errors[].message`. Optional `GITHUB_TOKEN`. |
| **Hugging Face Hub API** (`huggingface_collector.py`) | `GET /api/models`, `GET /api/models/{model_id}` | Model `id`, `downloads`, `likes`, `pipeline_tag`, `library_name`, `tags` (capped at 10), `lastModified` / `createdAt` | `applied-ml`: `sort=downloads`<br>`dev-platform`: `search=coder&sort=downloads` | `10s` timeout, strips oversized `cardData`/`siblings` before raw storage, validates list/dict structure, handles `429`. Optional `HUGGINGFACE_TOKEN`. |
| **Stack Exchange API v2.3** (`stackexchange_collector.py`) | `GET /2.3/questions`, `GET /2.3/tags/{tag}/info` | `question_id`, `title`, `score`, `view_count`, `answer_count`, `is_answered`, `tags`, `creation_date`, `link` (or tag `count`) | `applied-ml`: `tagged=langchain;llm;pytorch`<br>`dev-platform`: `tagged=fastapi;postgresql;python` | `10s` timeout, pagination via `has_more`, checks API `error_id` inside `200` envelopes, logs `backoff` directive. Optional `STACKEXCHANGE_KEY`. |

> **Why single `topic:` qualifiers on GitHub?** GitHub's `/search/repositories` returns `HTTP 422` when qualifiers such as `topic:llm OR topic:rag` are joined with `OR` without plain text search terms. Using single-qualifier queries (`topic:llm`, `topic:fastapi`) works reliably without a Personal Access Token.

---

## 8. Modular Architecture

### Backend (`backend/app/`)

| Module | Responsibility |
|---|---|
| [`main.py`](backend/app/main.py) | FastAPI app factory (`v0.2.0`), CORS middleware, `DatabaseError` → `503` handler, structured request logging with `X-Request-Id`. |
| [`core/config.py`](backend/app/core/config.py), [`core/logging.py`](backend/app/core/logging.py) | `pydantic-settings` environment loader and single-line JSON stdout logger for cloud log streams. |
| [`auth/dependencies.py`](backend/app/auth/dependencies.py), [`auth/models.py`](backend/app/auth/models.py) | `alg`-routed Supabase JWT decoder (`HS256` & `ES256`/`RS256` JWKS), `get_current_user`, `require_roles`, `resolve_effective_scope`. |
| [`collectors/`](backend/app/collectors/) | `BaseCollector` contract (`collect`, `collect_with_options`, `CollectedRecord`, `CollectorError`) + 3 independent provider clients. |
| [`processing/normalizer.py`](backend/app/processing/normalizer.py) | Pure functions converting raw provider payloads into UTC-normalized `ProcessedMetric` models (`NormalizationError` on bad types). |
| [`services/ingestion_service.py`](backend/app/services/ingestion_service.py) | Fault-isolated multi-provider orchestrator coordinating collection, raw storage, normalization, processed storage, and run status. |
| [`storage/database.py`](backend/app/storage/database.py), [`postgres_repository.py`](backend/app/storage/postgres_repository.py), [`repository.py`](backend/app/storage/repository.py) | `psycopg_pool.ConnectionPool` manager, `DataRepository` ABC, parameterized `PostgresRepository`, and `InMemoryDemoRepository` for dev/tests. |
| [`api/v1/`](backend/app/api/v1/) | Route handlers ([`routes_health.py`](backend/app/api/v1/routes_health.py), [`routes_dashboard.py`](backend/app/api/v1/routes_dashboard.py), [`routes_insights.py`](backend/app/api/v1/routes_insights.py)) and Pydantic schemas ([`schemas.py`](backend/app/api/v1/schemas.py)). |

### Frontend (`frontend/src/`)

| Module | Responsibility |
|---|---|
| [`services/supabaseAuth.js`](frontend/src/services/supabaseAuth.js) | Singleton `@supabase/supabase-js` client (PKCE, `autoRefreshToken`, `persistSession`), Google OAuth sign-in/out, proactive token refresh, OAuth callback error parser. |
| [`services/apiClient.js`](frontend/src/services/apiClient.js) | Fetch wrapper attaching `Authorization: Bearer <jwt>` (or dev-only `X-Demo-Persona`) and raising typed `ApiError(message, status)`. |
| [`App.jsx`](frontend/src/App.jsx) | Auth session listener (`onAuthStateChange`), login gate, filter state, `401`/`403` error handling, and dashboard orchestration. |
| [`components/LoginScreen.jsx`](frontend/src/components/LoginScreen.jsx) | Unauthenticated Google Sign-In screen with dev-only demo mode entry (`import.meta.env.DEV`). |
| [`components/Sidebar.jsx`](frontend/src/components/Sidebar.jsx) | Desktop persistent sidebar + accessible native `<dialog>` mobile drawer showing active user, role, and auth mode. |
| [`components/KpiCards.jsx`](frontend/src/components/KpiCards.jsx), [`AnalyticsCharts.jsx`](frontend/src/components/AnalyticsCharts.jsx) | Database-backed KPI summary cards and Recharts `BarChart` (provider distribution) + `LineChart` (daily UTC activity trends). |
| [`components/ProviderStatusPanel.jsx`](frontend/src/components/ProviderStatusPanel.jsx), [`IngestionRunsPanel.jsx`](frontend/src/components/IngestionRunsPanel.jsx), [`MetricsTable.jsx`](frontend/src/components/MetricsTable.jsx) | Provider health cards, Admin **Ingestion Target Team** selector & sync buttons, Manager/Admin run history, and paginated responsive explorer table. |

---

## 9. Database Design & Row-Level Security

### Entity-Relationship Diagram

```mermaid
erDiagram
    organisations ||--o{ teams : contains
    organisations ||--o{ user_profiles : employs
    teams ||--o{ user_profiles : default_team
    user_profiles ||--o{ user_roles : has
    organisations ||--o{ user_roles : scopes
    teams ||--o{ user_roles : scopes
    data_providers ||--o{ ingestion_runs : tracks
    organisations ||--o{ ingestion_runs : owns
    teams ||--o{ ingestion_runs : scopes
    ingestion_runs ||--o{ raw_data : captures
    data_providers ||--o{ raw_data : originates
    raw_data ||--o{ processed_data : normalizes_into
    data_providers ||--o{ processed_data : attributes
```

### Tables & Responsibilities

| Table | Purpose | Key Constraints & Indexes |
|---|---|---|
| `organisations` | Top-level tenant boundaries | `slug` UNIQUE, `is_active` |
| `teams` | Squads within an organisation (`Applied ML & LLMs`, `Developer Platform`) | `organisation_id` FK, `uq_teams_org_slug` |
| `user_profiles` | App user records keyed by Supabase `auth.users.id` | `email` NOT NULL UNIQUE, `organisation_id` FK, `default_team_id` FK |
| `user_roles` | Role assignments (`admin`, `manager`, `member`) | `chk_manager_requires_team`, `uq_user_roles_scope`, `idx_user_roles_user_org_team` |
| `data_providers` | External source registry (`github`, `huggingface`, `stackexchange`) | `slug` UNIQUE CHECK, `status` (`healthy`, `degraded`, `error`, `pending`), `last_refresh_at` |
| `ingestion_runs` | Audit trail for manual/scheduled/seed runs | `batch_id`, `provider_results` (`JSONB`), `status` (`running`, `completed`, `partial`, `failed`), `idx_ingestion_runs_provider_latest` |
| `raw_data` | **Immutable Bronze Layer:** raw external `JSONB` + SHA-256 hash + processing audit | `uq_raw_data_dedup` `(provider_id, organisation_id, COALESCE(team_id, zero-uuid), payload_hash)`, `processing_status`, `processing_error` |
| `processed_data` | **Cleaned Silver/Gold Layer:** typed UTC metrics for fast dashboard queries | `uq_processed_raw_metric` `(raw_data_id, metric_name, entity_key)`, `idx_processed_org_team_recorded`, `idx_processed_dimensions_gin` (`GIN`) |

### Why Separate `raw_data` and `processed_data` in PostgreSQL?
- **Auditability & Reprocessing:** Raw provider payloads are untrusted external JSON stored immutably in `raw_data`. If normalization rules change later, metrics can be re-derived without re-querying rate-limited external APIs.
- **Single-Engine Simplicity:** Using PostgreSQL `JSONB` + `GIN` indexing alongside strict relational foreign keys gives one developer ACID multi-tenancy and semi-structured storage without operating a separate NoSQL database.
- **SQL Analytics Examples:** [`database/queries/analytics_queries.sql`](database/queries/analytics_queries.sql) contains a 4-table `INNER/LEFT JOIN` explorer query and a `GROUP BY` provider/team aggregation query.

### Row-Level Security (RLS)
Migrations [`002_rls_policies.sql`](database/migrations/002_rls_policies.sql) and [`003_milestone2_pipeline_and_fixes.sql`](database/migrations/003_milestone2_pipeline_and_fixes.sql) enable RLS across tenant tables (`organisations`, `teams`, `user_profiles`, `user_roles`, `ingestion_runs`, `raw_data`, `processed_data`, `data_providers`) using `SECURITY DEFINER` helpers (`is_app_admin()`, `current_user_org_id()` with `SET search_path = public`):
- `raw_data` is restricted to `admin` only.
- `processed_data` restricts non-Admins to their organisation and either their assigned team or organisation-wide (`team_id IS NULL`) rows.
- `ingestion_runs` is visible to `admin` and `manager` (for their org/team) only.

---

## 10. Authentication & Authorization

1. **Google Sign-In (Frontend):** [`supabaseAuth.js`](frontend/src/services/supabaseAuth.js) initializes `@supabase/supabase-js` with `flowType: 'pkce'`, `autoRefreshToken: true`, `persistSession: true`, and `detectSessionInUrl: true`. Clicking **Sign in with Google** calls `supabase.auth.signInWithOAuth({ provider: 'google' })`.
2. **Automatic User Provisioning (Database):** On `INSERT INTO auth.users`, [`004_auth_user_provisioning.sql`](database/migrations/004_auth_user_provisioning.sql) runs `public.handle_new_auth_user()` (`SECURITY DEFINER`, `SET search_path = public`):
   - Assigns the default organisation (`11111111-1111-1111-1111-111111111111`) and **Developer Platform** team (`aaaa2222-2222-2222-2222-222222222222`).
   - Assigns strictly the `'member'` role in `public.user_roles` — never trusting `role` or `organisation_id` in OAuth metadata.
   - Raises a `unique_violation` exception if the email already exists in `user_profiles` under a different UUID (preventing orphaned Auth accounts without silently transferring roles).
3. **JWT Verification & Role Lookup (Backend):** [`dependencies.py`](backend/app/auth/dependencies.py) reads the JWT header `alg`:
   - `ES256` / `RS256`: Verified against `<SUPABASE_URL>/auth/v1/.well-known/jwks.json` using a cached `PyJWKClient` and `PyJWT[crypto]` (`audience="authenticated"`). `SUPABASE_JWT_SECRET` is **not** required when using ECC `ES256`.
   - `HS256`: Verified with `SUPABASE_JWT_SECRET` (`audience="authenticated"`).
   - `none` or unsupported algorithms: Rejected with `401 Unauthorized`.
   - Authoritative `role`, `organisation_id`, and `team_id` are loaded from PostgreSQL (`PostgresRepository.get_user_by_id`), never from request headers or JWT metadata.
4. **Development Demo Guard:** `X-Demo-Persona` is accepted **only** when `APP_ENV == "development"` and `ENABLE_DEMO_SEED_FALLBACK == true` and no `Authorization: Bearer` token is sent.

---

## 11. Role Permissions Matrix

| Capability | Member | Manager | Admin |
|---|---|---|---|
| Sign in with Google & view own profile (`/api/me`) | Yes | Yes | Yes |
| View assigned team & org-wide shared metrics (`/api/dashboard/*`, `/api/records`) | Own team + shared | Own team + shared | All organisations & teams |
| View other teams' private metrics in same org | No (`403`) | No (`403`) | Yes |
| View other organisations' data | No (`403`) | No (`403`) | Yes |
| View provider health status (`/api/providers/status`) | Yes | Yes | Yes |
| View ingestion run audit history (`/api/ingestion/runs`) | No (`403`) | Yes (org/team scope) | Yes (all) |
| Trigger multi-provider or per-provider ingestion (`POST /api/ingestion/trigger`) | No (`403`) | No (`403`) | **Yes (Admin-only)** |
| Inspect raw audit summary (`/api/v1/admin/raw-audit-summary`) & `raw_data` | No (`403`) | No (`403`) | Yes |

---

## 12. API Documentation

Interactive OpenAPI documentation is served at `/docs` when the FastAPI server is running.

### Endpoint Summary

| Method | Path | Required Role | Description |
|---|---|---|---|
| `GET` | `/api/health` *(alias `/health`)* | Public | Service liveness and database connectivity check (`connected: true/false`). |
| `GET` | `/api/me` *(alias `/api/v1/me`)* | Any authenticated | Returns server-verified `user_id`, `email`, `full_name`, `role`, `organisation_id`, `team_id`, `auth_source`. |
| `GET` | `/api/organisations` | Any authenticated | Lists permitted organisations (Admins: all active; others: own org). |
| `GET` | `/api/teams` | Any authenticated | Lists permitted teams (Members: assigned team only). |
| `GET` | `/api/providers/status` | Any authenticated | Returns status, `last_refresh_at`, and `records_tracked` for all 3 providers. |
| `GET` | `/api/dashboard/summary` | Any authenticated | Aggregated KPI counts (`repositories_collected`, `models_collected`, `questions_collected`, `total_processed_records`, `total_raw_records`, `active_providers`). |
| `GET` | `/api/dashboard/provider-stats` | Any authenticated | Per-provider processed counts, totals, and averages. |
| `GET` | `/api/dashboard/trends` | Any authenticated | Daily UTC record counts and metric totals grouped by `bucket_date` and `provider_slug`. |
| `GET` | `/api/dashboard/recent-records` | Any authenticated | Latest normalized records (`limit` 1–50). |
| `GET` | `/api/records` | Any authenticated | Paginated explorer (`page`, `page_size` 1–100, `provider`, `search`, `date_from`, `date_to`, `organisation_id`, `team_id`). |
| `GET` | `/api/ingestion/runs` | `Admin`, `Manager` | Recent ingestion runs with `provider_results` breakdown. |
| `POST` | `/api/ingestion/trigger` | **`Admin` only** | Runs collection, raw storage, normalization, and processed storage for all 3 providers or one specified provider. |
| `GET` | `/api/v1/admin/raw-audit-summary` | **`Admin` only** | Returns `raw_data` record count. |

*(Legacy Milestone 1 compatibility aliases `/api/v1/providers/status`, `/api/v1/organisations`, `/api/v1/teams`, and `/api/v1/insights/overview` are also retained.)*

### Example Request & Response: `GET /api/dashboard/summary`

**Request:**
```http
GET /api/dashboard/summary?provider=github HTTP/1.1
Authorization: Bearer <supabase_access_token>
```

**Response (`200 OK`):**
```json
{
  "repositories_collected": 20,
  "models_collected": 0,
  "questions_collected": 0,
  "total_processed_records": 20,
  "total_raw_records": 50,
  "active_providers": 3,
  "last_refresh_at": "2026-12-18T09:45:12.401200+00:00",
  "contains_demo_seed": false,
  "data_notice": "Live public API metrics from GitHub, Hugging Face, and Stack Exchange (not internal Progress data)."
}
```

### Example Request & Response: `POST /api/ingestion/trigger` (Team-Scoped)

**Request:**
```http
POST /api/ingestion/trigger HTTP/1.1
Authorization: Bearer <admin_supabase_access_token>
Content-Type: application/json

{
  "organisation_id": "11111111-1111-1111-1111-111111111111",
  "team_id": "aaaa2222-2222-2222-2222-222222222222"
}
```

**Response (`200 OK`):**
```json
{
  "id": "b7c4e890-1234-4a11-9000-112233445566",
  "batch_id": "9f2a1c34-5678-4b22-8000-665544332211",
  "provider_slug": null,
  "organisation_id": "11111111-1111-1111-1111-111111111111",
  "team_id": "aaaa2222-2222-2222-2222-222222222222",
  "triggered_by": "<admin_user_uuid>",
  "trigger_type": "manual",
  "status": "completed",
  "records_collected": 50,
  "records_processed": 50,
  "error_message": null,
  "provider_results": {
    "github": { "status": "completed", "collected": 20, "processed": 20, "normalization_errors": 0 },
    "huggingface": { "status": "completed", "collected": 15, "processed": 15, "normalization_errors": 0 },
    "stackexchange": { "status": "completed", "collected": 15, "processed": 15, "normalization_errors": 0 }
  },
  "started_at": "2026-12-18T09:44:50.100000+00:00",
  "completed_at": "2026-12-18T09:45:12.401200+00:00"
}
```

*(Calling `POST /api/ingestion/trigger` as a `Manager` or `Member` returns `403 Forbidden`. Passing a `team_id` that does not belong to `organisation_id` returns `400 Bad Request`.)*

---

## 13. Installation & Local Development (Windows)

### Prerequisites
- **Python 3.11+** (tested with Python 3.14 on Windows)
- **Node.js 20+** and **npm**
- **Supabase project** (required for live PostgreSQL persistence and Google OAuth; optional for isolated unit tests or dev demo mode)

### 1. Clone the Repository
```powershell
git clone https://github.com/Manjulakkundi/progress-ai-engineering-insights-hub.git
cd progress-ai-engineering-insights-hub
```

### 2. Backend Setup & Run
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run automated backend tests (isolated from live DB/APIs)
python -m pytest -v

# Start FastAPI dev server
uvicorn app.main:app --reload --port 8000
```
Verify backend health at `http://127.0.0.1:8000/api/health` and OpenAPI docs at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup & Run
In a second PowerShell terminal:
```powershell
cd frontend
npm.cmd install
npm.cmd test
npm.cmd run dev
```
*(If your Windows `PATH` resolves `npm` to a broken PowerShell shim, use `npm.cmd`, or run `node .\node_modules\vite\bin\vite.js` directly.)*

Open `http://localhost:5173`.
- **With `frontend/.env` configured:** Click **Sign in with Google** to authenticate via Supabase PKCE OAuth.
- **Without `frontend/.env` (local dev only):** Click **Enter Local Dev Demo Mode (Member)** on the login screen (requires `APP_ENV=development` and `ENABLE_DEMO_SEED_FALLBACK=true` in the backend).

---

## 14. Environment Variables

All variable names are listed in [`.env.example`](.env.example). Never commit `.env`, `backend/.env`, or `frontend/.env`.

### Backend Variables (`backend/.env` or Render Environment)

| Variable | Required? | Purpose |
|---|---|---|
| `APP_ENV` | **Required (Prod)** | Set to `production` on Render (`development` locally). Disables `X-Demo-Persona` when not `development`. |
| `ENABLE_DEMO_SEED_FALLBACK` | **Required (Prod)** | Set to `false` in production (`true` only for local dev fallback). |
| `CORS_ORIGINS` | **Required (Prod)** | Comma-separated allowed frontend origin URL(s), e.g., your Vercel domain (no trailing slash). |
| `DATABASE_URL` | **Required (Live DB)** | Supabase PostgreSQL connection string (use Supavisor pooler URI on Render). |
| `SUPABASE_URL` | **Required (Auth)** | Supabase project URL used for `ES256`/`RS256` JWKS verification (`/auth/v1/.well-known/jwks.json`). |
| `SUPABASE_JWT_SECRET` | **Conditional** | Required only if verifying `HS256`-signed Supabase JWTs; optional when using `ES256` (ECC P-256). |
| `SUPABASE_ANON_KEY` | Optional | Declared in `Settings`; not currently read by backend routes. |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional (Server-only) | Declared in `Settings`; never expose to frontend code or commit to Git. |
| `APP_NAME` | Optional | OpenAPI title override. |
| `LOG_LEVEL` | Optional | Logging threshold (default `INFO`). |
| `DB_CONNECT_TIMEOUT_SECONDS` | Optional | PostgreSQL connection/pool timeout in seconds (`1`–`60`, default `5`). |
| `DB_STATEMENT_TIMEOUT_MS` | Optional | Per-query SQL timeout in ms (`500`–`60000`, default `8000`). |
| `DB_POOL_MIN_SIZE` / `DB_POOL_MAX_SIZE` | Optional | `psycopg_pool` bounds (defaults `1` and `5`). |
| `DEFAULT_ORGANISATION_ID` | Optional | Fallback organisation UUID for ingestion runs when omitted. |
| `GITHUB_TOKEN` | Optional | GitHub PAT to raise Search API rate limits above unauthenticated quotas. |
| `HUGGINGFACE_TOKEN` | Optional | Hugging Face token for higher Hub API rate limits. |
| `STACKEXCHANGE_KEY` | Optional | Stack Exchange app key to raise daily quota above 300 req/day. |

### Frontend Variables (`frontend/.env` or Vercel Environment)

| Variable | Required? | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | **Required** | Backend API base URL (`http://127.0.0.1:8000` locally, or your Render service URL on Vercel). |
| `VITE_SUPABASE_URL` | **Required (Google Auth)** | Supabase project URL for `@supabase/supabase-js`. |
| `VITE_SUPABASE_ANON_KEY` | **Required (Google Auth)** | Supabase public `anon` key for client-side OAuth PKCE sessions. |

---

## 15. Database Setup & Migrations

Open **Supabase Dashboard → SQL Editor** and execute the SQL scripts in this exact order (for full step-by-step instructions, see [`docs/SUPABASE_SETUP.md`](docs/SUPABASE_SETUP.md)):

1. [`database/migrations/001_initial_schema.sql`](database/migrations/001_initial_schema.sql) — Creates all 8 tables, foreign keys, `CHECK` constraints, and B-tree/GIN/unique indexes.
2. [`database/migrations/002_rls_policies.sql`](database/migrations/002_rls_policies.sql) — Enables RLS and creates tenant/role policies.
3. [`database/migrations/003_milestone2_pipeline_and_fixes.sql`](database/migrations/003_milestone2_pipeline_and_fixes.sql) — Adds `raw_data.processing_status` / `processing_error`, `uq_processed_raw_metric`, multi-provider `ingestion_runs` columns, `SET search_path = public`, and `user_roles`/`data_providers` policies.
4. [`database/migrations/004_auth_user_provisioning.sql`](database/migrations/004_auth_user_provisioning.sql) — Installs `handle_new_auth_user()` trigger on `auth.users` to auto-provision Google users as `member` in `Developer Platform`.

Then run **one** seed script:
- **Live ingestion (recommended):** [`database/seed/002_production_bootstrap.sql`](database/seed/002_production_bootstrap.sql) — Inserts the 3 `data_providers`, default organisation (`11111111-1111-1111-1111-111111111111`), and teams (`Applied ML & LLMs`, `Developer Platform`) with zero demo metrics.
- **Local/demo exploration only:** [`database/seed/001_demo_seed.sql`](database/seed/001_demo_seed.sql) — Inserts clearly labelled `is_demo_seed = TRUE` fixtures and synthetic demo personas.

To promote a signed-in Google user to `admin` or `manager`, update their row in `public.user_roles` in Supabase SQL Editor.

---

## 16. Deployment Architecture (Vercel, Render & Supabase)

| Service | Component Hosted | Configuration Notes |
|---|---|---|
| **Vercel** | React + Vite SPA (`frontend/`) | Root directory `frontend`, build command `npm run build`, output `dist`. Set `VITE_API_BASE_URL` (Render URL), `VITE_SUPABASE_URL`, and `VITE_SUPABASE_ANON_KEY`. |
| **Render** | FastAPI Backend (`backend/`) | Root directory `backend`, build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `APP_ENV=production`, `ENABLE_DEMO_SEED_FALLBACK=false`, `CORS_ORIGINS=<vercel-url>`, `DATABASE_URL` (Supabase pooler), and `SUPABASE_URL`. |
| **Supabase** | Managed PostgreSQL + Google Auth | Configure Google OAuth provider in **Authentication → Providers → Google**, set **Site URL** to your Vercel URL, and add both `https://<vercel-domain>/**` and `http://localhost:5173/**` to **Redirect URLs**. |

*(Note: Early planning documents in `docs/ARCHITECTURE.md` proposed Azure App Service, whereas actual deployment targets **Vercel + Render + Supabase**.)*

---

## 17. CI/CD Pipeline

The repository includes a GitHub Actions Continuous Integration workflow at [`.github/workflows/ci.yml`](.github/workflows/ci.yml), triggered on every `push` and `pull_request` to `main`:

1. **`backend-tests` (`ubuntu-latest`, Python `3.11`):** Installs `backend/requirements.txt` and runs `python -m pytest -v`.
2. **`frontend-tests` (`ubuntu-latest`, Node.js `20`):** Runs `npm ci`, `npm test -- --run` (Vitest), and `npm run build` (Vite production bundle) in `frontend/`.

**Honest CI/CD Scope:**
- Automated **testing and production build** run on every push/PR to `main`.
- Automated **secret scanning** (e.g., `gitleaks`), **dependency vulnerability scanning** (`pip-audit`, `npm audit`), and **GitHub Actions-triggered deployment** are **not** yet configured in `.github/workflows/ci.yml` (Vercel and Render deploy via their platform Git integrations).

---

## 18. Testing Strategy & Verified Results

Each layer (`collectors`, `processing`, `storage`, `auth/rbac`, `api`, `migrations`, `frontend auth/API`) is tested independently using mocked HTTP sessions, mocked DB pools, and isolated in-memory repositories so tests never depend on external APIs or live Supabase credentials.

| Suite | Command | Verified Result | Coverage Summary |
|---|---|---|---|
| **Backend (`pytest`)** | `cd backend && .\.venv\Scripts\python.exe -m pytest -v` | **33 passed, 0 failed** (`11.83s`, 1 Starlette `httpx` deprecation warning) | Collectors (pagination, timeouts, rate limits, GitHub `422` detail, team query options), UTC normalizer & invalid-type rejection, `IngestionService` (dedup retries, provider-level & partial failures, team isolation), `PostgresRepository` (parameterized SQL & `503` connection failures), migration `004` static invariants, RBAC & JWT (`HS256`, `ES256` JWKS, `alg=none`, cross-org/team `403`, mismatched `team_id` `400`). |
| **Frontend (`vitest`)** | `cd frontend && node .\node_modules\vitest\vitest.mjs run` | **4 passed (4/4)** (`875ms`) | `@supabase/supabase-js` PKCE client initialization, Google OAuth call, Bearer token header injection (omitting `X-Demo-Persona`), `401`/`403` `ApiError` handling, OAuth URL error extraction. |
| **Frontend Build** | `cd frontend && node .\node_modules\vite\bin\vite.js build` | **Succeeded** (`7.05s`, 497 modules) | Production bundle compiles cleanly to `frontend/dist/`. |
| **Manual RBAC Verification** | See [`docs/RBAC_TEST_RESULTS.md`](docs/RBAC_TEST_RESULTS.md) | **7/7 scenarios passed** | Verified Admin/Manager/Member permissions and `Developer Platform` (`0` records) vs. `Applied ML & LLMs` (`50` records) isolation using dev `X-Demo-Persona` harness. |

---

## 19. Scalability Considerations (3,000-User Design Target)

**Target Assumptions (Design Level — Not Load-Tested):**
- **3,000 registered users** across ~15 organisations (~200 users/org) and ~150 teams (~20 users/team).
- **~15% DAU (~450 daily users)** and **~120–150 peak concurrent users** (~25–40 read req/sec peak; >95% reads).

**How the Architecture Addresses This Scale:**
1. **Decoupled Ingestion:** Users read pre-cleaned `processed_data`; external API calls occur only on Admin-triggered (or future scheduled) runs, never per page load.
2. **Composite & GIN Indexes:** `idx_processed_org_team_recorded`, `idx_processed_provider_category`, and `idx_processed_dimensions_gin` avoid sequential scans across `processed_data`.
3. **Bounded Connection Pooling & Pagination:** `psycopg_pool.ConnectionPool` (`min=1`, `max=5`, `statement_timeout=8000ms`) works with Supabase's Supavisor pooler; `/api/records` enforces `page_size <= 100`.
4. **In-Process JWKS Caching:** `@lru_cache` on `_get_jwk_client` prevents fetching Supabase's `.well-known/jwks.json` on every request.

> **Important:** 3,000-user capacity is a **design target only**. Formal load testing (e.g., Locust / k6) has **not** been executed.

---

## 20. Security Considerations

- **No Secrets in Git:** `.gitignore` blocks `.env` and `.env.*` (allowing `.env.example` with empty variable names only). `SUPABASE_SERVICE_ROLE_KEY` is never exposed to `frontend/`.
- **Defense-in-Depth Access Control:** Frontend hides restricted buttons for UX only; FastAPI enforces JWT verification, `require_roles(...)`, and `resolve_effective_scope(...)`, backed by PostgreSQL RLS policies (`002` + `003`).
- **Privilege Escalation Prevention:** `004_auth_user_provisioning.sql` hardcodes `'member'` and ignores any role/org fields in Google OAuth metadata.
- **SQL Injection & Input Validation:** All PostgreSQL queries in `PostgresRepository` use parameterized `%s` placeholders; query parameters and bodies are strictly validated with Pydantic/FastAPI constraints (enum patterns, bounded page sizes, date-range checks).
- **Untrusted External Data:** External JSON responses are parsed with `10s` timeouts, oversized Hugging Face fields are stripped before storage, no `eval`/`exec` is used, and React JSX escapes rendered strings.

---

## 21. Known Limitations & Gaps

1. **No Automated Secret/Dependency Scan or Auto-Deploy in CI:** `.github/workflows/ci.yml` runs tests and builds, but does not yet run `gitleaks`, `pip-audit`, `npm audit`, or automated deployment jobs.
2. **Manual Ingestion Trigger Only:** Scheduled background ingestion (cron / worker) is not yet implemented; an Admin triggers ingestion manually via the UI or `POST /api/ingestion/trigger`.
3. **No Infrastructure as Code (IaC) Committed:** Render, Vercel, and Supabase resources are configured via dashboards rather than Terraform/Bicep.
4. **Limited Unauthenticated External Quotas:** Without `GITHUB_TOKEN` or `STACKEXCHANGE_KEY`, repeated ad-hoc refreshes can hit GitHub (`60 req/hr`) or Stack Exchange (`300 req/day`) unauthenticated limits.
5. **No Load Testing or Automated Frontend Component Integration Suite:** Backend `3,000`-user scale and frontend UI flows (beyond `authAndApi.test.js`) have not been automated-load-tested or E2E-tested with Playwright.
6. **Bundle Size Warning:** Vite reports a >500 kB single JS chunk (`~893 kB` raw / `~251 kB` gzip) because Recharts and `@supabase/supabase-js` are bundled without manual route/chunk splitting.
7. **Submission Artifacts Pending:** Final Part C AI working log synthesis (`docs/AI_WORKING_LOG.md`), 10-case evaluation table with >=3 documented system failure cases, and the <=5-minute demo video remain to be finalized prior to submission.

---

## 22. Monitoring, Troubleshooting & Maintenance

- **Health Probe:** `GET /api/health` checks FastAPI liveness and runs `SELECT 1` via `PostgresRepository.check_health()`, returning `status: "ok"` (`connected: true`) or `status: "degraded"` (`connected: false`).
- **Structured JSON Logs:** [`logging.py`](backend/app/core/logging.py) emits single-line JSON to stdout (`timestamp`, `level`, `logger`, `message`, `request_id`, `duration_ms`, `provider`, `error`) readable in Render Logs. Every HTTP response carries `X-Request-Id`.
- **Common Troubleshooting:**
  - **Google Sign-In on Vercel redirects to `localhost`:** Add your Vercel production URL to **Supabase → Authentication → URL Configuration → Site URL** and **Redirect URLs** (`https://<your-vercel-app>.vercel.app/**`).
  - **New Google user gets `403 Forbidden`:** Verify [`004_auth_user_provisioning.sql`](database/migrations/004_auth_user_provisioning.sql) was applied in Supabase and that the user's email did not collide with an existing `user_profiles` row under a different UUID.
  - **GitHub returns `HTTP 422`:** Do not join `topic:` qualifiers with `OR` without text terms in `/search/repositories`.
  - **Windows `npm` shim / `ENOSPC`:** If `npm` fails due to `PATH` or `C:` cache space, use `npm.cmd` with a custom cache path (`--cache <dir>`) or invoke `node .\node_modules\vite\bin\vite.js` directly.

---

## 23. Estimated Monthly Cloud Cost (3,000 Users)

> These figures are indicative planning estimates, not actual invoices or guaranteed future prices. Actual costs depend on usage, resource requirements, retention, deployment region, and provider pricing changes. The 3,000-user capacity is a design target and has not been validated through a production load test.

| Service | Assessment / Free Tier | Estimated Production (3,000 Users / ~450 DAU) | Assumptions |
|---|---|---|---|
| **Vercel (Frontend SPA)** | **$0 / mo** (Hobby) | **$0 – $20 / mo** (Hobby / Pro) | Static CDN delivery for React SPA; Pro ($20/mo) if commercial/team seats required. |
| **Render (FastAPI Web Service)** | **$0 / mo** (Free — spins down on idle) | **$7 – $25 / mo** (Starter / Standard) | Always-on instance(s) (`$7` Starter 512 MB or `$25` Standard 2 GB) to avoid cold starts under an illustrative planning assumption of 25–40 req/sec peak (not a measured benchmark). |
| **Supabase (PostgreSQL + Auth)** | **$0 / mo** (Free — 500 MB DB, 50k MAU) | **$25 / mo** (Pro) | 3,000 users (<100k MAU), illustrative planning estimates of ~330k `processed_data` rows/year and ~400 MB/year of `raw_data` JSONB (not measured production usage), daily automated backups, Supavisor pooling. |
| **GitHub Actions (CI)** | **$0 / mo** (Public repo) | **$0 / mo** | Standard Ubuntu runners on public repository. |
| **Total Estimated Cost** | **$0 / month** | **~$32 – $70 / month** | Excludes optional paid third-party API tiers; the application currently uses public API access subject to each provider's rate limits and usage policies (not guaranteed to remain free). |

---

## 24. Project Decisions & Trade-Offs

| Decision | Alternative Considered | Trade-Off & Rationale |
|---|---|---|
| **FastAPI Modular Monolith** | Microservices + Celery + Redis | One deployable backend keeps debugging, testing, and operations manageable by a single developer at the cost of coupling API and manual ingestion in one process. |
| **Supabase PostgreSQL + `JSONB`** | PostgreSQL + MongoDB/CosmosDB | Keeps relational RBAC/tenants and semi-structured `raw_data` in one managed ACID engine; avoids operating two databases. |
| **Decoupled Batch Ingestion** | Real-time API calls on user load | Protects 3,000 users from GitHub/Stack Exchange rate limits and slow external latencies; data freshness depends on ingestion cadence. |
| **Allowlisted `ES256`/`RS256` JWKS + `HS256` JWT Verification** | `HS256` secret only | Validates the JWT header `alg` against an explicit allowlist (`HS256`, `ES256`, `RS256`), rejecting unsupported or unsigned (`none`) tokens with `401`. Verifies `ES256`/`RS256` signatures using trusted Supabase JWKS keys (`SUPABASE_URL`, no `SUPABASE_JWT_SECRET` required) and verifies `HS256` only when `SUPABASE_JWT_SECRET` is configured. |
| **`psycopg3` Parameterized SQL** | Heavy ORM (SQLAlchemy) | Explicit SQL gives full control over `ON CONFLICT` deduplication, `JSONB` casting, and timeouts with minimal boilerplate. |

---

## 25. Future Roadmap

1. **CI Security & Dependency Scanning:** Add `gitleaks`, `pip-audit`, and `npm audit` steps to `.github/workflows/ci.yml`.
2. **Automated Scheduled Ingestion:** Add a scheduled GitHub Actions cron or Render Cron Job calling an authenticated ingestion endpoint/CLI every 2–4 hours.
3. **Code Splitting & Frontend Tests:** Split Recharts into a lazy chunk and add React Testing Library UI integration tests.
4. **Formal Load & Evaluation Suite:** Execute k6/Locust benchmarks against the 3,000-user assumption and complete the >=10-case evaluation matrix (including >=3 failure cases) + Part C reflection for final submission.
5. **Infrastructure as Code:** Add Terraform or Render/Supabase config-as-code definitions for reproducible provisioning.

---

## 26. Author & Project Information

- **Repository:** [`Manjulakkundi/progress-ai-engineering-insights-hub`](https://github.com/Manjulakkundi/progress-ai-engineering-insights-hub)
- **Live Application:** [Open AI Engineering Insights Hub](https://progress-ai-insights-frontend.vercel.app/)
- **Author:** Manjunath Lakkundi
- **Context:** Technical Assessment — *AI Engineering Intern Assignment (2026 Edition)*, Office of the Chief AI Officer, Progress Software
- **Supporting Documentation:** [`docs/`](docs/) ([Architecture](docs/ARCHITECTURE.md), [Database Schema](docs/DATABASE_SCHEMA.md), [API Docs](docs/API_DOCUMENTATION.md), [Supabase Setup](docs/SUPABASE_SETUP.md), [RBAC Results](docs/RBAC_TEST_RESULTS.md), [Requirements Checklist](docs/REQUIREMENTS_CHECKLIST.md))
