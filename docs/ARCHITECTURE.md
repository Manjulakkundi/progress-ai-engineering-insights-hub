# System Architecture — AI Engineering Insights Hub

> **Public Data Demonstration Notice:** This application is a technical assessment prototype built for Progress Software's AI Engineering Intern role. All metrics collected from **GitHub**, **Hugging Face**, and **Stack Exchange**, as well as the organisation/team seed records, represent **public developer ecosystem data and demonstration fixtures** — not internal Progress Software company data.

---

## 1. Architectural Philosophy (Designed for One Developer)

A common failure mode when building enterprise dashboards is adopting distributed-systems patterns (microservices, message brokers, separate ETL clusters) designed for large platform teams. For **one developer** to build, test, deploy, monitor, and modify live during an assessment call, the system uses a **modular monolith** paired with **managed cloud PaaS services**:

| Layer | Technology | Why Chosen for One Developer |
|---|---|---|
| **Frontend SPA** | React + Vite + JavaScript + Recharts | Fast HMR, zero SSR server maintenance, widely understood, lightweight static bundle served cleanly. |
| **Backend API & ETL** | Python + FastAPI + Pydantic + Requests | Single codebase for REST API, RBAC enforcement, data collectors, and normalization; auto-generated OpenAPI docs; strict type validation. |
| **Database & Auth** | Supabase PostgreSQL + Supabase Auth (Google) | Managed Postgres with built-in OAuth2/JWT, Row-Level Security (RLS), and standard SQL migrations without managing DB patching or auth servers. |
| **Hosting & CI/CD** | Azure App Service + GitHub Actions | Managed runtime with built-in log streaming, environment config, TLS, and push-to-deploy pipelines (no Kubernetes or VM patching). |

---

## 2. High-Level Architecture Diagram

```mermaid
flowchart LR
    subgraph Providers["Public Data Providers (Untrusted External Sources)"]
        GH["GitHub REST API"]
        HF["Hugging Face Hub API"]
        SE["Stack Exchange API v2.3"]
    end

    subgraph Backend["Azure App Service — FastAPI Modular Monolith"]
        COL["Collectors Layer\n(HTTP + Rate Limits)"]
        STG["Storage Layer\n(Repository / SQL)"]
        PRC["Processing Layer\n(Clean & Aggregate)"]
        API["API & RBAC Layer\n(JWT + Role Guards)"]
    end

    subgraph Data["Managed Supabase Platform"]
        AUTH["Supabase Auth\n(Google OAuth2 / JWT)"]
        DB[("PostgreSQL\nraw_data | processed_data\norgs | teams | roles")]
    end

    subgraph Client["Browser — React + Vite + Recharts"]
        UI["Enterprise Dashboard\n(Filters, KPIs, Charts, Tables)"]
    end

    GH --> COL
    HF --> COL
    SE --> COL
    COL -->|"Immutable JSONB"| STG
    STG --> DB
    DB -->|"Read Raw"| PRC
    PRC -->|"Normalized Metrics"| DB
    UI -->|"Google Sign-In"| AUTH
    UI -->|"HTTPS + Bearer JWT"| API
    AUTH -.->|"JWKS / JWT Verify"| API
    API -->|"Scoped Queries + RLS"| DB
```

### Independent Testability Boundaries

Each backend module has a narrow interface so it can be unit- and integration-tested independently:

1. **Collection (`backend/app/collectors/`):** Accepts a provider config/HTTP session (mockable via `responses` or `unittest.mock`) and returns validated raw envelopes. Tested without a database.
2. **Storage (`backend/app/storage/`):** Persists `ingestion_runs`, `raw_data`, and `processed_data` via parameterized SQL/repository interfaces. Tested against a test DB or in-memory repository stub.
3. **Processing (`backend/app/processing/`):** Pure functions transforming raw provider JSON into normalized `ProcessedMetricRecord` Pydantic models. Zero network or DB dependencies — deterministic unit tests.
4. **Presentation & API (`backend/app/api/` + `frontend/`):** FastAPI routes tested with `TestClient` and mocked auth/repository dependencies; React UI tested independently against typed mock/API responses.

---

## 3. Data Provider Integrations

All three providers are independent platforms (not three endpoints on one API). Ingestion is **scheduled or admin-triggered**, never executed inline during regular user page loads.

| Provider | Base Endpoint & Auth | Collected Signals | Raw Storage | Processed Metrics | Rate-Limit & Resilience Plan |
|---|---|---|---|---|---|
| **1. GitHub API** | `https://api.github.com` (Optional `GITHUB_TOKEN` PAT for 5,000 req/hr; 60 req/hr unauth) | Tracked AI/OSS repos: `stargazers_count`, `forks_count`, `open_issues_count`, latest release tag/date, recent commit count | Full JSON response per repo in `raw_data` (`provider_id = github`) | `repo_stars`, `repo_forks`, `open_issues`, `release_count` | Conditional requests via `ETag` / `If-None-Match`; timeout 10s; exponential backoff on `403`/`429` checking `X-RateLimit-Reset`. |
| **2. Hugging Face API** | `https://huggingface.co/api` (`/models`, `/datasets`, optional `HF_TOKEN`) | Top/trending AI models & datasets: `downloads`, `likes`, `pipeline_tag`, `library_name`, `lastModified` | Full model/dataset list payload in `raw_data` (`provider_id = huggingface`) | `model_downloads`, `model_likes`, `dataset_downloads`, `pipeline_share` | Limit `limit=50` per tag/sort; retry transient `5xx`/`429` with jitter; truncate oversized card fields before storage. |
| **3. Stack Exchange API** | `https://api.stackexchange.com/2.3` (`/questions`, `/tags`, optional `STACKEXCHANGE_KEY`) | AI engineering tags (`llm`, `rag`, `fastapi`, `pytorch`, `langchain`): `question_count`, `answer_count`, `is_answered`, `view_count`, `score` | Gzip-decoded JSON envelope in `raw_data` (`provider_id = stackexchange`) | `tag_questions`, `answered_rate`, `avg_question_score`, `thread_views` | Respect mandatory `backoff` field in SE responses; stay well under 300/day unauth quota (<= 10 calls/run). |

---

## 4. Raw vs. Processed Data Separation

- **`raw_data` (Bronze / Immutable Audit Layer):**
  - Stores the exact JSON payload (`payload JSONB`), `payload_hash` (SHA-256 for deduplication), `http_status`, `source_endpoint`, `fetched_at`, and `ingestion_run_id`.
  - Never mutated by UI requests. Allows re-running normalization logic when transformation rules evolve (crucial for Part B change requests).
- **`processed_data` (Silver/Gold Analytics Layer):**
  - Stores cleaned, strongly typed records: `metric_category`, `metric_name`, `entity_key`, `entity_name`, `metric_value` (NUMERIC), `unit`, `dimensions` (JSONB for tag/language/pipeline), `recorded_at`, `organisation_id`, `team_id`, and `raw_data_id` FK.
  - Indexed for fast dashboard queries across 3,000 users without touching raw JSON blobs.

---

## 5. Multi-Tenancy & Role-Based Access Control (RBAC)

### Segmentation Model
Data access is segmented at three levels:
1. **Organisation (`organisation_id`)**: Top-level tenant boundary (e.g., *Progress AI Lab Demo*, *Enterprise Platform Group*).
2. **Team (`team_id`)**: Functional squad inside an organisation (e.g., *Applied ML*, *Developer Experience*, *Data Engineering*).
3. **User (`user_id` / `auth.uid()`)**: Individual authenticated account mapped to an organisation, primary team(s), and role.

> **Shared vs. Scoped Data:** Provider watchlists and ingestion runs can belong to a specific `organisation_id` + `team_id`, or have `team_id IS NULL` for organisation-wide shared benchmarks.

### Role Matrix

| Capability | Member | Manager | Admin |
|---|---|---|---|
| View own profile & assigned team metrics | Yes | Yes | Yes |
| View organisation-wide shared metrics (`team_id IS NULL`) | Yes | Yes | Yes |
| View *other* teams' private metrics in same org | No | No (own team only) | Yes |
| View *other* organisations' data | No | No | Yes |
| Export team CSV / filtered dashboard views | Yes | Yes | Yes |
| Trigger team-scoped provider refresh | No | No (Admin-only in M2) | Yes |
| Trigger global / multi-provider ingestion | No | No | Yes |
| View `ingestion_runs` audit history | No | Yes (own team/org) | Yes |
| Manage team watchlist tags / repos | No | Yes (own team) | Yes |
| Manage users, roles, providers & global runs | No | No | Yes |
| Inspect `raw_data` & failed `ingestion_runs` logs | No | Summary only | Full access |

### Enforcement Strategy (Never Trust the Frontend)
1. **Frontend (UX only):** Reads role from authenticated `/api/v1/me` response to hide admin/manager controls from Members.
2. **FastAPI Backend (Primary API Gate):** Validates Supabase JWT signature/claims, loads user profile + role + org/team memberships from DB (never trusts client-supplied `role`, `org_id`, or `user_id` headers/params without authorization checks), and enforces `require_role(...)` + scope filters on every query.
3. **PostgreSQL Row-Level Security (Database Gate):** Even if a query bug occurs in application code, RLS policies on `processed_data`, `raw_data`, `teams`, and `user_profiles` restrict rows using `auth.uid()` and role helper functions. (Backend uses a scoped user context or explicitly verified service role only for background ingestion jobs.)

---

## 6. Scale Design for 3,000 Users & Monthly Cost Estimate

### Realistic Usage Assumptions
- **Total User Base:** 3,000 registered users across **15 organisations** (~200 users/org) and **150 teams** (~20 users/team).
- **Daily Active Users (DAU):** ~15% = **450 DAU**; average 3 dashboard sessions/day (~1,350 sessions/day).
- **Peak Concurrency:** ~120–150 concurrent users during morning check-in hours (09:00–10:30 local).
- **Request Profile:** Each page load triggers ~4 lightweight API calls (`/me`, `/kpis`, `/metrics`, `/providers/status`) -> peak ~25–40 req/sec; ~95% reads, <5% writes.
- **Data Volume:** 3 providers × ~50 entities/run × 6 runs/day = ~900 processed rows/day (~330k rows/year) and ~30 MB/month of raw JSONB.

### How One Architecture Handles 3,000 Users Without Complexity
1. **Decoupled Ingestion:** Users never trigger live external API calls on page load. All dashboards read pre-cleaned `processed_data`.
2. **Targeted Indexes:** Composite B-tree indexes on `(organisation_id, team_id, recorded_at DESC)` keep dashboard queries under 20 ms at 330k+ rows.
3. **In-Process TTL Cache + Pagination:** Short 60-second response caching for identical org/team filter reads and `LIMIT/OFFSET` (or keyset) pagination on tables protect DB connections.
4. **Connection Pooling:** Use Supabase's Supavisor transaction pooler (`port 6543`) for FastAPI workers.

### Estimated Monthly Cloud Cost (3,000 Users vs. Assessment Tier)

| Component | Assessment / Demo Tier | Production Estimate (3,000 Users) |
|---|---|---|
| **Azure App Service** | Free (`F1`) or Basic (`B1`) (~$0–$13/mo) | Basic `B1` / Standard `S1` (1–2 instances): **~$13–$35/mo** |
| **Supabase (PostgreSQL + Auth)** | Free tier (500 MB DB, 50k MAU) (**$0/mo**) | Supabase Pro (8 GB DB, daily backups, 100k MAU): **$25/mo** |
| **GitHub Actions CI/CD** | Free (2,000 min/mo public/private) (**$0/mo**) | Free on public repo: **$0/mo** |
| **Azure Monitor / Log Analytics** | First 5 GB/mo free (**$0/mo**) | ~2–3 GB structured logs/mo: **$0–$5/mo** |
| **Total Estimated Monthly Cost** | **$0 – $13 / month** | **~$38 – $65 / month** |

*Budget Alert:* Configure an Azure Cost Management budget alert at **$10/month** (50%, 80%, 100% thresholds) during cloud setup.

---

## 7. Safety, Logging & Operations

### Short Safety Note
- **Secrets Management:** `.env` files are gitignored; `.env.example` contains variable names only. Production secrets live in Azure App Service Application Settings and GitHub Actions Secrets. CI runs secret scanning on every push.
- **Input Validation:** All query parameters (`organisation_id`, `team_id`, `provider`, `date_range`, `limit`) are strictly validated via Pydantic/FastAPI `Query` constraints (UUID/enum/range bounds). SQL uses parameterized queries only.
- **Untrusted External Data:** Provider JSON is treated as untrusted input — payloads are size-checked, parsed safely with timeouts, never evaluated with `eval`/`exec`, and rendered safely in React JSX (automatic HTML escaping; no `dangerouslySetInnerHTML`).
- **Access Control:** JWT validation + backend RBAC + PostgreSQL RLS.

### Monitoring, Maintenance & Troubleshooting
- **Structured Logging:** Every request and ingestion run logs JSON (`timestamp`, `level`, `request_id`, `endpoint`, `status_code`, `duration_ms`, `provider`, `error_code`) to stdout, captured automatically by Azure App Service Log Stream & Log Analytics.
- **Health Checks:** `GET /health` (liveness) and `GET /api/v1/providers/status` (last run success/failure per provider).
- **Known Limitations (Current Milestone):**
  1. Milestone 1 runs with clearly labelled demonstration seed data and starter endpoints; live Supabase Auth OAuth and live scheduled provider ingestion are wired in subsequent milestones.
  2. In-memory TTL cache (planned for M3) is per-instance; scaling beyond 2 App Service instances would later justify a shared cache.
  3. Stack Exchange unauthenticated quota (300 req/day) restricts ad-hoc refreshes without `STACKEXCHANGE_KEY`.

---

## 8. Decision Log & Ambiguity Analysis

| Uncertainty / Question | Options Considered | Decision Made & Trade-Off |
|---|---|---|
| **Which domain fits "multiple providers across orgs & teams"?** | (A) Sales CRM mockups, (B) Cloud billing aggregator, (C) Public AI Engineering Insights Hub | **Chose (C):** Directly aligns with the Office of the Chief AI Officer using rich, verifiable public APIs (GitHub, Hugging Face, Stack Exchange) without needing proprietary credentials. |
| **PostgreSQL vs. NoSQL (MongoDB/CosmosDB)?** | (A) CosmosDB/Mongo for raw JSON, (B) PostgreSQL with `JSONB` | **Chose (B):** Relational integrity for orgs/teams/roles/users AND `JSONB` + GIN indexing for raw provider payloads in a single managed database. |
| **Separate ETL worker service vs. modular monolith?** | (A) Celery + Redis + separate worker container, (B) FastAPI modular monolith + scheduled trigger | **Chose (B):** One deployable backend keeps maintenance, local debugging, and Azure costs minimal for a single developer. |
| **Stakeholder Questions for Version 2** | N/A (required by PDF Part C) | 1. Which internal engineering KPIs would replace/augment public repos? 2. Should Managers be allowed to create custom provider queries or only pick from Admin-approved templates? 3. What data retention window (e.g., 90 vs. 365 days) is required for `raw_data` audit compliance? |
