# API Documentation — AI Engineering Insights Hub

All endpoints return JSON and emit a `X-Request-Id` response header for structured log correlation.

---

## 1. Authentication & Security Rules

- **Production / Staging (`APP_ENV != "development"` or `ENABLE_DEMO_SEED_FALLBACK=false`):**
  - Requires `Authorization: Bearer <supabase_jwt>` signed by Supabase Auth (HS256 via `SUPABASE_JWT_SECRET` or RS256/ES256 via `SUPABASE_URL` JWKS).
  - User role (`admin`, `manager`, `member`), `organisation_id`, and `team_id` are loaded from PostgreSQL (`user_profiles` + `user_roles`). Client-supplied role or demo headers are **ignored/rejected** (`401 Unauthorized`).
- **Local Development (`APP_ENV=development` and `ENABLE_DEMO_SEED_FALLBACK=true`):**
  - When no Bearer token is provided, `X-Demo-Persona: admin | manager | member` selects one of the seeded demo personas for local RBAC testing.

---

## 2. Endpoints

### Health & Provider Status

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/health` (alias `/health`) | Public | Returns service liveness, database backend type (`supabase_postgresql` or `in_memory_demo`), and `connected: true/false`. |
| `GET` | `/api/providers/status` (alias `/api/v1/providers/status`) | Authenticated | Lists all 3 providers (`github`, `huggingface`, `stackexchange`), health status, `last_refresh_at`, and `records_tracked`. |

### Identity & Tenant Scope

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/me` (alias `/api/v1/me`) | Authenticated | Returns server-verified `user_id`, `email`, `role`, `organisation_id`, `team_id`, and `auth_source`. |
| `GET` | `/api/organisations` (alias `/api/v1/organisations`) | Authenticated | Admins see all active organisations; Managers/Members see only their own organisation. |
| `GET` | `/api/teams` (alias `/api/v1/teams`) | Authenticated | Admins see requested org teams; Managers see org teams; Members see only their assigned team. |

### Dashboard Analytics

Common optional query parameters (enforced against caller's RBAC scope):
- `organisation_id` (UUID; cross-org requests by non-Admins return `403`)
- `team_id` (UUID; cross-team requests by Members/Managers return `403`)
- `provider` (`github` | `huggingface` | `stackexchange`)
- `date_from`, `date_to` (ISO-8601 UTC timestamps; `date_from > date_to` returns `400`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/dashboard/summary` | Authenticated | Aggregated KPIs: `repositories_collected`, `models_collected`, `questions_collected`, `total_processed_records`, `total_raw_records`, `active_providers`, `last_refresh_at`, `contains_demo_seed`, `data_notice`. |
| `GET` | `/api/dashboard/provider-stats` | Authenticated | Provider-wise counts, totals, averages, and refresh timestamps. |
| `GET` | `/api/dashboard/trends` | Authenticated | Daily UTC buckets (`bucket_date`, `provider_slug`, `record_count`, `total_value`) for trend charts. |
| `GET` | `/api/dashboard/recent-records` | Authenticated | Latest cleaned records (`limit` 1..50, default 10). |
| `GET` | `/api/records` | Authenticated | Paginated, searchable explorer (`search`, `page` >= 1, `page_size` 1..100). Returns `{ items, total, page, page_size, total_pages }`. |

### Ingestion & Audit

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/ingestion/runs` | `Admin`, `Manager` | Recent ingestion runs with status (`running`, `completed`, `partial`, `failed`), counts, and `provider_results`. Members receive `403`. |
| `POST` | `/api/ingestion/trigger` | **`Admin` only** | Runs the multi-provider pipeline (`collect -> save raw -> normalize -> save processed -> update run`). Optional body `{ "provider": "github" | "huggingface" | "stackexchange", "organisation_id": "...", "team_id": "..." }`. Non-Admins receive `403`. |
| `GET` | `/api/v1/admin/raw-audit-summary` | **`Admin` only** | Returns count of records in `raw_data`. |

---

## 3. Error Codes

| Status | Meaning |
|---|---|
| `400 Bad Request` | Invalid date range (`date_from > date_to`) or invalid local demo persona. |
| `401 Unauthorized` | Missing, expired, or invalid JWT (or unauthenticated request in production mode). |
| `403 Forbidden` | Insufficient role (e.g., Manager/Member calling `/api/ingestion/trigger`) or cross-org/cross-team access attempt. |
| `422 Unprocessable Entity` | Invalid query parameter format (e.g., unknown `provider` enum or out-of-range `page_size`). |
| `503 Service Unavailable` | Database connection/timeout error (`DatabaseError`) or unconfigured JWT verification. |
