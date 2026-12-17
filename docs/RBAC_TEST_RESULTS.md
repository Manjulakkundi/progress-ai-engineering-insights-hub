# Manual RBAC & Tenant Isolation Verification Results

## 1. Test Purpose

Verify through manual API and dashboard testing that backend Role-Based Access Control (RBAC) and team-level data scoping behave as designed across the **Admin**, **Manager**, and **Member** roles:

- **Admin** can read provider status and trigger multi-provider data ingestion.
- **Manager** can inspect ingestion run history for their permitted scope, but cannot trigger ingestion (`403 Forbidden`).
- **Member** cannot inspect ingestion history or trigger ingestion (`403 Forbidden`), and their dashboard/record views are isolated to their assigned team (**Developer Platform**).

---

## 2. Test Roles & Scope Context

| Role | Header Value (`X-Demo-Persona`) | Assigned Team Scope |
|---|---|---|
| **Admin** | `admin` | Full organisation & global ingestion control |
| **Manager** | `manager` | `Applied ML & LLMs` team |
| **Member** | `member` | `Developer Platform` team |

---

## 3. Concise Results Summary Table

| # | Role | Action / Scenario | Endpoint & HTTP Method | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| 1 | Admin | Access provider status | `GET /api/providers/status` | `200 OK` with provider status list | Successful (`200 OK`) | Pass |
| 2 | Admin | Trigger data ingestion | `POST /api/ingestion/trigger` | `200 OK` and ingestion pipeline runs | Successful | Pass |
| 3 | Manager | View ingestion history | `GET /api/ingestion/runs` | `200 OK` with permitted run history | Successful (`200 OK`) | Pass |
| 4 | Manager | Trigger data ingestion | `POST /api/ingestion/trigger` | `403 Forbidden` | `HTTP 403 Forbidden` | Pass |
| 5 | Member | View ingestion history | `GET /api/ingestion/runs` | `403 Forbidden` | `HTTP 403 Forbidden` | Pass |
| 6 | Member | Trigger data ingestion | `POST /api/ingestion/trigger` | `403 Forbidden` | `HTTP 403 Forbidden` | Pass |
| 7 | Member | View dashboard / team-scoped records | `GET /api/dashboard/summary`, `GET /api/records` | Filtered to `Developer Platform` team; excludes `Applied ML & LLMs` records | Filtered to `Developer Platform`; displayed `0` records because the 50 ingested records belong to `Applied ML & LLMs` | Pass |

---

## 4. Detailed Verification Notes

1. **Admin — Provider Status (`GET /api/providers/status`):**
   - **Expected:** Admin is authorized to view status and refresh timestamps for configured providers.
   - **Actual:** Request succeeded and returned provider status data.

2. **Admin — Trigger Ingestion (`POST /api/ingestion/trigger`):**
   - **Expected:** Admin is authorized to trigger the ingestion pipeline (`require_roles(Role.ADMIN)`).
   - **Actual:** Ingestion triggered successfully.

3. **Manager — Ingestion History (`GET /api/ingestion/runs`):**
   - **Expected:** Manager is permitted to view ingestion audit history (`require_roles(Role.ADMIN, Role.MANAGER)`).
   - **Actual:** Request succeeded and returned ingestion run history.

4. **Manager — Trigger Ingestion (`POST /api/ingestion/trigger`):**
   - **Expected:** Rejected because ingestion triggering is restricted to `Admin`.
   - **Actual:** Returned `HTTP 403 Forbidden`.

5. **Member — Ingestion History (`GET /api/ingestion/runs`):**
   - **Expected:** Rejected because ingestion history is restricted to `Admin` and `Manager`.
   - **Actual:** Returned `HTTP 403 Forbidden`.

6. **Member — Trigger Ingestion (`POST /api/ingestion/trigger`):**
   - **Expected:** Rejected because ingestion triggering is restricted to `Admin`.
   - **Actual:** Returned `HTTP 403 Forbidden`.

7. **Member — Team-Scoped Dashboard Isolation (`GET /api/dashboard/summary`, `GET /api/records`):**
   - **Expected:** Member queries are server-scoped via `resolve_effective_scope` to the Member's assigned team (**Developer Platform**) and must not expose records scoped to **Applied ML & LLMs**.
   - **Actual:** The Member dashboard was filtered to the **Developer Platform** team and displayed **0 records** because all 50 ingested records belong to **Applied ML & LLMs**.

---

## 5. Limitations

- **Development Auth Harness Only:** These manual verification tests used the local development `X-Demo-Persona` header mechanism (`APP_ENV=development` and `ENABLE_DEMO_SEED_FALLBACK=true`), **not** production Google or Microsoft OAuth sign-in tokens.
- Production OAuth / Supabase JWT end-to-end verification against live provider tokens remains outside the scope of these manual tests.
