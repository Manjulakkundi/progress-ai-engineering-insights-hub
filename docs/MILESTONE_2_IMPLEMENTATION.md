# Milestone 2 Implementation Summary

## 1. Data Processing Flow

```text
GitHub API ─────────┐
Hugging Face API ───┼─▶ [Collectors] ─▶ raw_data (JSONB, sha256 dedup)
Stack Exchange API ─┘         │                  │
                              │ (fault-isolated) ▼
                              │          [Normalizer (UTC + validation)]
                              │            ├─ valid ──▶ processed_data (deduped)
                              │            └─ invalid ▶ raw_data.processing_status='failed' + error
                              ▼
                     ingestion_runs + data_providers status updated
                              │
                              ▼
                 FastAPI /api/dashboard/* & /api/records (RBAC + Pagination)
                              │
                              ▼
              React + Recharts Dashboard (KPIs, Charts, Runs, Explorer)
```

---

## 2. Database & Corrective Migration Decisions

1. **Corrective Migration `003_milestone2_pipeline_and_fixes.sql`:**
   - Kept `001_initial_schema.sql` and `002_rls_policies.sql` intact without silent edits.
   - Added `processing_status` and `processing_error` on `raw_data` so malformed provider payloads remain auditable without breaking valid records.
   - Added unique index `uq_processed_raw_metric (raw_data_id, metric_name, entity_key)` to guarantee idempotent retries.
   - Added `batch_id`, `provider_results`, and nullable `provider_id` on `ingestion_runs` for multi-provider runs.
   - Hardened `002_rls_policies.sql` functions with `SET search_path = public` and added missing `SELECT` policies on `user_roles` and `data_providers`.
2. **Valid Hex UUID Fix in `database/seed/001_demo_seed.sql`:**
   - Milestone 1 used non-hex UUID prefixes (`p111...`, `r111...`, `d111...`) which PostgreSQL rejects. Replaced with valid hex UUIDs (`e111...`, `f111...`, `c111...`) and added `002_production_bootstrap.sql` for non-demo initialization.

---

## 3. Repository & Connection Layer

- `backend/app/storage/database.py` uses `psycopg_pool.ConnectionPool` with `connect_timeout` (default 5s) and PostgreSQL `statement_timeout` (default 8000ms).
- `backend/app/storage/postgres_repository.py` executes strictly parameterized SQL (`%s` placeholders) for all tenant lookups, ingestion writes, dashboard aggregations, trend buckets, and paginated searches.
- If `DATABASE_URL` is configured, `PostgresRepository` is selected automatically; if DB connectivity fails, `DatabaseError` maps to `503 Service Unavailable` and `/api/health` reports `status: "degraded", connected: false`.

---

## 4. What Is Implemented vs. Requires Manual Configuration

| Component | Implemented in Code | Manual Configuration Required |
|---|---|---|
| PostgreSQL schema, RLS & corrective migration | Yes (`database/migrations/001..003`) | Run SQL files in your Supabase SQL Editor |
| `PostgresRepository` & connection pooling | Yes (`psycopg[binary,pool]`) | Set `DATABASE_URL` in `backend/.env` |
| 3 Live Collectors + `IngestionService` | Yes (tested with mocked HTTP) | Optional `GITHUB_TOKEN` / `STACKEXCHANGE_KEY` for higher quotas; run `POST /api/ingestion/trigger` as Admin |
| Supabase JWT + Google OAuth integration | Yes (HS256 + JWKS + frontend OAuth redirect) | Configure Google OAuth client in Supabase Dashboard & set `SUPABASE_*` / `VITE_SUPABASE_*` env vars |
