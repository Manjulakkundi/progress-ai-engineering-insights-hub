# Database Schema Proposal — Supabase PostgreSQL

## 1. Why Supabase PostgreSQL?

1. **Relational Integrity + Semi-Structured Raw Storage in One Engine:** Our domain requires strict foreign keys and multi-tenant isolation (`organisations -> teams -> user_profiles -> user_roles`), while external API responses vary by provider. PostgreSQL provides ACID relational tables alongside native `JSONB` (with `GIN` indexing) so we do not need to operate a second NoSQL database as a single developer.
2. **Managed Auth & Row-Level Security (RLS):** Supabase PostgreSQL integrates natively with Supabase Auth (`auth.uid()`), letting us enforce organisation/team/user segmentation inside the database as a second line of defense behind FastAPI.
3. **Zero-Ops Managed Hosting:** Automated backups, connection pooling (Supavisor), and predictable SQL migrations.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    organisations ||--o{ teams : has
    organisations ||--o{ user_profiles : employs
    teams ||--o{ user_profiles : primary_team
    user_profiles ||--o{ user_roles : assigned
    organisations ||--o{ user_roles : scoped_to
    teams ||--o{ user_roles : scoped_to

    data_providers ||--o{ ingestion_runs : executes
    organisations ||--o{ ingestion_runs : owns
    teams ||--o{ ingestion_runs : scopes

    ingestion_runs ||--o{ raw_data : captures
    data_providers ||--o{ raw_data : originates
    organisations ||--o{ raw_data : owns
    teams ||--o{ raw_data : scopes

    raw_data ||--o{ processed_data : transforms_into
    data_providers ||--o{ processed_data : attributes
    organisations ||--o{ processed_data : owns
    teams ||--o{ processed_data : scopes
```

---

## 3. Table Overview

| Table | Purpose | Key Constraints & Scoping |
|---|---|---|
| `organisations` | Top-level tenant boundaries | `slug` UNIQUE, `is_active` boolean |
| `teams` | Functional teams inside an org | `organisation_id` FK, UNIQUE `(organisation_id, slug)` |
| `user_profiles` | App user metadata linked to Supabase `auth.users` | `id` PK, `organisation_id` FK, `default_team_id` FK, `email` UNIQUE |
| `user_roles` | RBAC role assignments (`admin`, `manager`, `member`) | `role` CHECK constraint, scoped by `organisation_id` and optional `team_id` |
| `data_providers` | Registry of external sources (`github`, `huggingface`, `stackexchange`) | `slug` UNIQUE, `status` CHECK (`healthy`, `degraded`, `error`, `pending`) |
| `ingestion_runs` | Audit log of scheduled/manual collection runs | `status` CHECK (`running`, `completed`, `partial`, `failed`), duration/counts |
| `raw_data` | Immutable raw API payloads (`JSONB`) | `ingestion_run_id`, `provider_id`, `organisation_id`, `team_id`, `payload_hash` |
| `processed_data` | Cleaned, normalized metrics for dashboards | `raw_data_id` FK, `metric_value` NUMERIC(18,4), `recorded_at`, `organisation_id`, `team_id` |

---

## 4. Indexing Strategy (Built for 3,000 Users)

1. **Dashboard Filter & Time-Series Index (`idx_processed_org_team_time`):**
   - Composite B-tree on `processed_data (organisation_id, team_id, recorded_at DESC)` — accelerates the main Overview dashboard queries when filtering by org, team, and recent window.
2. **Provider & Metric Breakdown Index (`idx_processed_provider_category`):**
   - Composite B-tree on `processed_data (provider_id, metric_category, recorded_at DESC)` — speeds up per-provider charts and tables.
3. **Ingestion Deduplication Index (`uq_raw_provider_org_hash`):**
   - Unique index on `raw_data (provider_id, organisation_id, payload_hash)` (or per-run lookup `idx_raw_run_id`) — prevents storing duplicate identical API responses on repeated polls.
4. **JSONB Dimension Search (`idx_processed_dimensions_gin`):**
   - `GIN` index on `processed_data.dimensions` — enables fast filtering by tag (`llm`, `rag`, `python`) or library without altering table DDL.
5. **RBAC Lookup Index (`idx_user_roles_user_org`):**
   - Composite B-tree on `user_roles (user_id, organisation_id, team_id)` — keeps JWT-to-role authorization checks sub-millisecond on every API request.
6. **Latest Provider Run Partial Index (`idx_runs_provider_latest`):**
   - Index on `ingestion_runs (provider_id, started_at DESC)` — gives instant lookup for the "Provider Status & Last Data Refresh Time" widget.
7. **Processed Metric Deduplication (`uq_processed_raw_metric`):**
   - Added in Migration `003`: Unique index on `processed_data (raw_data_id, metric_name, entity_key)` so ingestion retries/reprocessing never duplicate metrics.
8. **Raw Processing Status (`idx_raw_data_processing_status`):**
   - Added in Migration `003`: Tracks `pending | processed | failed | skipped` plus `processing_error` on `raw_data` without discarding raw payloads on normalization failures.

---

## 5. SQL Artifacts

- Initial Schema Migration: [`database/migrations/001_initial_schema.sql`](../database/migrations/001_initial_schema.sql)
- Row-Level Security Policies: [`database/migrations/002_rls_policies.sql`](../database/migrations/002_rls_policies.sql)
- Milestone 2 Corrective & Pipeline Migration: [`database/migrations/003_milestone2_pipeline_and_fixes.sql`](../database/migrations/003_milestone2_pipeline_and_fixes.sql)
- Clearly Labelled Demo Seed Data: [`database/seed/001_demo_seed.sql`](../database/seed/001_demo_seed.sql) (fixed non-hex UUID prefixes in M2)
- Production Provider Bootstrap Seed: [`database/seed/002_production_bootstrap.sql`](../database/seed/002_production_bootstrap.sql)
- Analytics JOIN & Aggregation Queries: [`database/queries/analytics_queries.sql`](../database/queries/analytics_queries.sql)
