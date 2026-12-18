# AI Evaluation Cases — AI Engineering Insights Hub

> **Data Notice:** This application demonstrates an AI engineering analytics workflow using **public external APIs** (GitHub REST API, Hugging Face Hub API, and Stack Exchange API) together with **clearly labelled demo seed data**. It does **not** use proprietary or internal Progress Software data.

---

## 1. Evaluation Scope & Evidence Classification

To maintain strict reporting accuracy, every evaluation case below explicitly classifies its execution evidence:

| Status | Meaning |
| --- | --- |
| **Pass (Automated - Mocked)** | Verified by automated `pytest` (`33 passed, 1 warning` under `pytest 9.2.0`) or `vitest` (`4 passed` in `frontend/src/services/__tests__/authAndApi.test.js`) with mocked HTTP APIs and/or in-memory or mocked repositories. |
| **Pass (Live Unauthenticated Probe)** | Verified directly against a live public external endpoint without fabricated responses. |
| **Pass (Manual - Dev Harness)** | Verified against the running API/database using the development-only `X-Demo-Persona` header, as documented in [`RBAC_TEST_RESULTS.md`](RBAC_TEST_RESULTS.md). |
| **Partial / Weak Result** | Feature works under normal or mitigated conditions, or automated tests pass, but inspection/execution revealed a verified code weakness, environment coupling, build warning, or upstream API constraint. |
| **Fail (Historical Observed -> Mitigated)** | A real failure observed during development/testing whose root cause was identified and mitigated; listed explicitly with remaining limitations. |
| **Not Tested** | Proposed evaluation case requiring live end-to-end Supabase/OAuth/PostgreSQL execution or load infrastructure not yet executed in this workspace. |

---

## 2. Summary Matrix

| Test ID | Feature Being Evaluated | Provider / Layer | Verification Basis | Status |
| --- | --- | --- | --- | --- |
| `EVAL-01` | GitHub repository search & live unauthenticated collection | GitHub API | Automated (`test_collectors.py`) + Live Probe | Pass (Automated + Live Probe) |
| `EVAL-02` | Hugging Face popular AI models collection | Hugging Face API | Automated (`test_collectors.py`) | Pass (Automated - Mocked) |
| `EVAL-03` | Stack Exchange developer questions & `backoff` handling | Stack Exchange API | Automated (`test_collectors.py`) | Pass (Automated - Mocked) |
| `EVAL-04` | Provider HTTP error (`403` / `502`), timeout & isolation | All 3 Providers / Ingestion | Automated (`test_collectors.py`, `test_ingestion_pipeline.py`) | Pass (Automated - Mocked) |
| `EVAL-05` | Invalid, missing, or malformed external API payloads | All 3 Providers / Processing | Automated (`test_collectors.py`, `test_processing.py`, `test_ingestion_pipeline.py`) | Pass (Automated - Mocked) |
| `EVAL-06` | Raw-to-processed UTC normalization & schema mapping | Processing Pipeline | Automated (`test_processing.py`) | Pass (Automated - Mocked) |
| `EVAL-07` | Duplicate prevention & idempotent ingestion retries | Collectors / Storage | Automated (`test_collectors.py`, `test_ingestion_pipeline.py`) + SQL schema inspection | Pass (Automated - Mocked) |
| `EVAL-08` | Dashboard aggregation, filters, paginated records & independent `raw_count` | API / `PostgresRepository` | Automated (`test_api_starter.py`, `test_postgres_repo.py`) | Pass (Automated - Mocked; Live Postgres Not Tested) |
| `EVAL-09` | Organisation & team data isolation | RBAC / Scope Resolution | Automated (`test_rbac.py`, `test_ingestion_pipeline.py`) + Manual Dev Harness | Pass (Automated + Manual Dev Harness) |
| `EVAL-10` | Role-based access control (Admin / Manager / Member) | FastAPI RBAC | Automated (`test_rbac.py`) + Manual Dev Harness (`RBAC_TEST_RESULTS.md`) | Pass (Automated + Manual Dev Harness) |
| `EVAL-11` | JWT verification (`ES256` JWKS) & authentication failure | Auth (`dependencies.py`) | Automated (`test_rbac.py`, `authAndApi.test.js`) | Pass (Automated - Mocked) |
| `EVAL-12` | Database outage resilience & safe health degradation | PostgreSQL Repository / Health | Automated (`test_postgres_repo.py`) | Pass (Automated - Mocked) |
| `EVAL-13` | GitHub `/search/repositories` `HTTP 422` on multi-qualifier `OR` | GitHub API | Historical Live Failure -> Mitigated | Partial (Mitigated; Multi-Topic Limitation Remains) |
| `EVAL-14` | Test isolation vs. `.env` leakage & RBAC harness coupling | Backend Test Suite | Historical Failure Fixed + `test_rbac.py` Inspection | Partial (Weak Test Isolation in `test_rbac.py`) |
| `EVAL-15` | Frontend build bundle size & OAuth redirect origin handling | Frontend / Vercel / Supabase | `vite build` output + Historical Operational Issue | Partial (Weak Build Chunk Warning; Live OAuth E2E Not Automated) |
| `EVAL-16` | PostgreSQL `auth.uid()` RLS policies & Migration `004` conflict | Supabase PostgreSQL | SQL Migration Inspection (`002`, `004`) | Not Tested (Live SQL Execution Needed) |
| `EVAL-17` | 3,000-user concurrency & sustained ingestion throughput | Full Stack | Architecture Target Only | Not Tested (Proposed Load Test) |

---

## 3. Detailed Evaluation Cases

### Case `EVAL-01`: GitHub Public Repository Collection
- **Feature being evaluated:** GitHub REST API repository collection (`GitHubCollector`) and SHA-256 payload hashing.
- **Input or scenario:** Request public repositories using team-scoped query (`topic:fastapi` with `per_page=2, max_pages=1` live; paginated `search/repositories` payloads in automated tests).
- **Expected result:** Collector sends clean unauthenticated HTTP GET requests with timeouts, parses repository metadata (stars, forks, open issues, language, timestamps), computes deterministic SHA-256 payload hashes, and returns normalized collector records without requiring a PAT.
- **Actual result:**
  - Automated (`backend/tests/test_collectors.py`): Mocked GitHub search pagination and payload hashing passed.
  - Live probe: `GitHubCollector(per_page=2, max_pages=1).collect(search_query='topic:fastapi')` returned `2` public records (`fastapi/fastapi`, `headroomlabs-ai/headroom`).
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked + Live Unauthenticated Probe)
- **Explanation:** Confirms both the deterministic collector parsing logic and actual unauthenticated connectivity to GitHub's public `/search/repositories` endpoint under current query constraints.

---

### Case `EVAL-02`: Hugging Face Model Collection
- **Feature being evaluated:** Hugging Face Hub API collection (`HuggingFaceCollector`).
- **Input or scenario:** Fetch popular AI models sorted by downloads/trending metrics via mocked HTTP responses containing model ID, downloads, likes, pipeline tag, and timestamps.
- **Expected result:** Collector extracts valid model items, deduplicates repeated model IDs across pages/items, and records source identifiers and payloads for raw persistence.
- **Actual result:** Passed in `backend/tests/test_collectors.py` using mocked HTTP responses. No separate automated test hits live Hugging Face servers (manual live runs reported working by user context, but not verified inside pytest).
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** External HTTP calls are intentionally mocked in CI (`pytest`) to keep tests deterministic and immune to external rate limits or network flakiness.

---

### Case `EVAL-03`: Stack Exchange Developer Q&A Collection & Backoff Respect
- **Feature being evaluated:** Stack Exchange API collection (`StackExchangeCollector`), including API-instructed rate-limit backoff.
- **Input or scenario:** Mocked `/questions` JSON response containing AI/developer tags, scores, view counts, answer counts, creation timestamps, and a response `backoff` field / `error_id`.
- **Expected result:** Collector parses valid question items, respects Stack Exchange `backoff` instructions, and surfaces structured provider errors on `error_id` payloads rather than silently storing corrupt state.
- **Actual result:** Passed in `backend/tests/test_collectors.py` with mocked responses.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** Validates protocol-specific Stack Exchange behavior (embedded JSON `error_id` and `backoff` fields even on HTTP 200 or error envelopes) without hitting Stack Exchange live quotas during CI.

---

### Case `EVAL-04`: Provider Failure & Single-Provider Fault Isolation
- **Feature being evaluated:** Ingestion resilience when one provider fails (`HTTP 403` rate limit, `HTTP 502`, or `requests.Timeout`).
- **Input or scenario:**
  1. Collector tests simulate GitHub `403`, `requests.Timeout`, and Stack Exchange `502`.
  2. Ingestion pipeline test (`test_provider_failure_does_not_block_other_providers` in `backend/tests/test_ingestion_pipeline.py`) pairs a `FailingCollector` for one provider with `StaticCollector` implementations for the remaining two providers.
- **Expected result:** Failed provider logs an explicit error and records provider-level failure metadata, while the remaining two providers complete raw storage, normalization, and processed storage cleanly (`partial` or completed run status reflecting the failure).
- **Actual result:** Passed across all simulated failure cases in `test_collectors.py` and `test_ingestion_pipeline.py`.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** Ensures an outage or rate-limit exhaust on GitHub, Hugging Face, or Stack Exchange degrades only that provider's batch rather than aborting the entire `IngestionService` run.

---

### Case `EVAL-05`: Invalid, Missing, or Incomplete External API Data
- **Feature being evaluated:** Defensive validation and normalization error handling across collectors and processors.
- **Input or scenario:**
  - Malformed non-list JSON response for Hugging Face (`test_collectors.py`).
  - Missing optional Hugging Face fields (`downloads: None`, invalid `likes: "bad-int"`) (`test_processing.py`).
  - Invalid/negative Stack Exchange metrics (`"not-a-number"`, `-10`) raising `NormalizationError` (`test_processing.py`).
  - Mixed valid + invalid records within a single provider batch (`test_partial_normalization_failure_retains_raw_data_with_error` in `backend/tests/test_ingestion_pipeline.py`).
- **Expected result:** Optional invalid fields coerce safely to defaults where appropriate; structurally invalid records raise `NormalizationError`; **raw payloads are still retained in `raw_data` with `processing_error` recorded** while valid sibling records succeed into `processed_data`.
- **Actual result:** Passed in `test_collectors.py`, `test_processing.py`, and `test_ingestion_pipeline.py`.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** Demonstrates separation of raw ingestion from normalized analytics: bad upstream records can be audited or reprocessed later instead of being silently dropped or crashing valid records.

---

### Case `EVAL-06`: Raw-to-Processed Data Transformation & UTC Normalization
- **Feature being evaluated:** Data cleaning, UTC timestamp standardization, and canonical `processed_data` projection.
- **Input or scenario:** GitHub, Hugging Face, and Stack Exchange raw payloads containing mixed timezone offsets and provider-specific timestamps (`test_processing.py`).
- **Expected result:** All timestamps convert accurately to UTC; provider-specific attributes (e.g., repository stars, model downloads, question scores/tags) map into standardized processed fields with clear `provider_slug`, `source_id`, `organisation_id`, and `team_id` attribution.
- **Actual result:** Passed in `backend/tests/test_processing.py`.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** Guarantees consistent cross-provider comparisons and time-series charting (`trends`) regardless of each upstream API's native timestamp format.

---

### Case `EVAL-07`: Duplicate Data Handling & Retry Idempotency
- **Feature being evaluated:** Duplicate suppression across collector pagination and raw/processed persistence layers.
- **Input or scenario:**
  - Duplicate items within paginated responses (`test_collectors.py`).
  - Running `IngestionService` twice against identical provider outputs (`test_ingestion_completes_all_three_providers_and_deduplicates_retries` in `backend/tests/test_ingestion_pipeline.py`).
  - Inspection of `PostgresRepository` SQL (`ON CONFLICT DO NOTHING` on `raw_data` and `processed_data`).
- **Expected result:** Retrying ingestion does not insert duplicate rows into `raw_data` or `processed_data`, keeping metrics accurate and retries safe.
- **Actual result:** Automated in-memory deduplication passed in `test_collectors.py` and `test_ingestion_pipeline.py`; `PostgresRepository` uses `ON CONFLICT DO NOTHING` in SQL inserts.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked; SQL `ON CONFLICT` inspected, not live-replayed in pytest)
- **Explanation:** Idempotent persistence allows admins to re-run failed or partial ingestion jobs without inflating dashboard totals.

---

### Case `EVAL-08`: Dashboard Aggregation Accuracy & Provider `raw_count` Reporting (**Historical Weakness Fixed**)
- **Feature being evaluated:** Analytics endpoints (`/api/dashboard/summary`, `/api/dashboard/provider-stats`, `/api/dashboard/trends`, `/api/dashboard/recent-records`, `/api/records`) and repository aggregation accuracy in `PostgresRepository.get_provider_stats()`.
- **Input or scenario:**
  1. Isolated FastAPI `TestClient` tests in `backend/tests/test_api_starter.py` (`_build_isolated_client()` using `InMemoryDemoRepository`).
  2. Regression tests in `backend/tests/test_postgres_repo.py` (`test_postgres_provider_stats_counts_raw_data_independently_and_preserves_api_schema` and `test_postgres_provider_stats_enforces_org_and_team_scoping`) using mocked PostgreSQL database pools/cursors across unequal counts (`raw_count > processed_count`, including `raw_count=3, processed_count=0`), equal counts (`raw_count == processed_count`), API schema checks, and multi-org/multi-team isolation (`org_1`, `org_2`, `team_a`, `team_b`, and `team_id=None`).
- **Expected result:** Provider-level raw_count and processed_count should independently reflect their respective underlying raw_data and processed_data records, with organisation, team, and date scoping, while preserving the existing API response schema.
- **Actual result:**
  - `test_api_starter.py` passed (`InMemoryDemoRepository`).
  - Both new regression tests in `backend/tests/test_postgres_repo.py` passed using mocked database pools/cursors, verifying independent `raw_count` vs. `processed_count`, `ProviderStatOut` API schema compatibility, symmetric organisation/team scoping, and `403` cross-scope rejection.
  - Full backend suite (`python -m pytest -v`) resulted in **`35 passed, 1 warning`** (pre-existing `StarletteDeprecationWarning` on `httpx` in `fastapi/testclient.py`).
  - **Verification Boundary:** Automated tests used mocked database pools/cursors; **no live Supabase PostgreSQL execution was performed** for the updated SQL query.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked; Live PostgreSQL Verification Not Performed)
- **Explanation:**
  - **Original Defect (Historical Context):** Previously, `PostgresRepository.get_provider_stats()` populated `raw_count=r["processed_count"]` from the `public.processed_data` aggregation instead of querying `public.raw_data`. When raw ingestion retained unprocessed or normalization-failed rows, PostgreSQL stats reported `raw_count == processed_count`, hiding raw records that were not processed.
  - **Correction:** `PostgresRepository.get_provider_stats()` now aggregates `public.processed_data` (`processed_agg`) and `public.raw_data` (`raw_agg`) in separate CTEs before left-joining onto `public.data_providers` (preventing Cartesian row multiplication across child tables), applying matching `organisation_id`, `team_id` (`team_id = %s::uuid OR team_id IS NULL`), and date filters (`pd.recorded_at` / `rd.fetched_at`) while keeping `ProviderStatRecord` and `ProviderStatOut` unchanged.
  - **Remaining Verification Step:** Because pytest uses mocked pools/cursors, executing `GET /api/dashboard/provider-stats` against a live Supabase PostgreSQL database remains an explicit manual/staging verification check.

---

### Case `EVAL-09`: Organisation & Team-Level Data Isolation
- **Feature being evaluated:** Backend scope enforcement (`resolve_effective_scope`) and team-scoped ingestion attribution (`TEAM_PROVIDER_OPTIONS`: `applied-ml` -> `topic:llm`, `dev-platform` -> `topic:fastapi`).
- **Input or scenario:**
  - Automated (`test_team_scoped_ingestion_uses_team_queries_and_preserves_isolation`, `test_org_and_team_isolation_enforced`): Query/ingest data across teams (`Applied ML & LLMs` vs. `Developer Platform`) and request cross-organisation or cross-team access as a restricted user.
  - Manual dev harness (`docs/RBAC_TEST_RESULTS.md`): Member scoped to `Developer Platform` queried dashboard while `50` ingested records belonged to `Applied ML & LLMs`.
- **Expected result:** Team-scoped ingestion attaches accurate `organisation_id` and `team_id`; cross-org/cross-team access returns `HTTP 403`; a Member in `Developer Platform` sees `0` records belonging to `Applied ML & LLMs`.
- **Actual result:**
  - Automated tests passed (`test_ingestion_pipeline.py`, `test_rbac.py`).
  - Manual dev-harness test confirmed Member dashboard returned `0` records for `Developer Platform` while `50` records existed for `Applied ML & LLMs`.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked + Manual Dev Harness)
- **Explanation:** Confirms tenant and team isolation in the FastAPI backend and ingestion pipeline; direct PostgreSQL RLS isolation under `auth.uid()` is tracked separately in `EVAL-16`.

---

### Case `EVAL-10`: Role-Based Access Restrictions (Admin, Manager, Member)
- **Feature being evaluated:** Endpoint authorization via `require_roles` across `/api/providers/status`, `/api/ingestion/runs`, `/api/ingestion/trigger`, and `/api/admin/audit`.
- **Input or scenario:** Exercise endpoints under `admin`, `manager`, and `member` identities in both `backend/tests/test_rbac.py` and manual API tests (`docs/RBAC_TEST_RESULTS.md`).
- **Expected result:**
  - **Admin:** Allowed on provider status, ingestion history, admin audit, and triggering ingestion (`200`).
  - **Manager:** Allowed on ingestion history (`200`); denied (`403`) on triggering ingestion.
  - **Member:** Allowed on team-scoped dashboard views (`200`); denied (`403`) on ingestion history, admin audit, and triggering ingestion.
- **Actual result:** All expectations matched in automated `test_rbac.py` and in all 7 manual checks logged in [`RBAC_TEST_RESULTS.md`](RBAC_TEST_RESULTS.md).
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked + Manual Dev Harness)
- **Explanation:** Backend enforces RBAC independent of frontend UI visibility. Note that manual verification used the development `X-Demo-Persona` header rather than live Google OAuth tokens.

---

### Case `EVAL-11`: JWT Validation (`ES256` JWKS) & Authentication Failure Handling
- **Feature being evaluated:** Supabase JWT verification (`_decode_supabase_jwt` using `PyJWKClient` and algorithm allowlist `("HS256", "ES256", "RS256")`), development-header rejection in production, and frontend 401/403 + token attachment.
- **Input or scenario:**
  - Production mode (`app_env != "development"` or `enable_demo_seed_fallback=False`) receiving `X-Demo-Persona` without Bearer token (`test_rbac.py`).
  - Expired JWT, unsigned `alg=none` JWT, unknown subject UUID (`test_rbac.py`).
  - Valid `ES256` JWT signed with test EC key verified via mocked JWKS endpoint even when `SUPABASE_JWT_SECRET` is configured (`test_rbac.py`).
  - Frontend `authAndApi.test.js` (`4 passed`): attaches Bearer token and handles unauthenticated / `401` / `403` states.
- **Expected result:** Production rejects `X-Demo-Persona` (`401`); expired/`alg=none` tokens return `401`; unknown profile UUIDs return `403`; `ES256` verifies via JWKS regardless of whether `SUPABASE_JWT_SECRET` is present.
- **Actual result:** Passed in `backend/tests/test_rbac.py` and `frontend/src/services/__tests__/authAndApi.test.js`.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** Prevents algorithm-confusion attacks and ensures production deployments enforce signed Supabase tokens rather than demo headers.

---

### Case `EVAL-12`: Database Connection Failure Handling
- **Feature being evaluated:** Graceful error handling and non-leaky API responses during PostgreSQL outages.
- **Input or scenario:** Inject `BrokenPoolManager` into `PostgresRepository` and call `/api/health` and `/api/dashboard/summary` (`backend/tests/test_postgres_repo.py`). Also verify parameterized cursor queries via mocked psycopg cursor.
- **Expected result:** `/api/health` reports `status: "degraded"` and `connected: False` (HTTP 200 diagnostic); `/api/dashboard/summary` returns `HTTP 503` without exposing raw database stack traces or connection credentials.
- **Actual result:** Passed in `backend/tests/test_postgres_repo.py`.
- **Pass / Fail / Partial / Not Tested:** **Pass** (Verified Automated - Mocked)
- **Explanation:** Prevents unhandled exceptions and secret/DSN leakage during transient Supabase or pool failures.

---

### Case `EVAL-13`: GitHub Search API `HTTP 422` Failure on Multi-Qualifier `OR` Queries (**Observed Failure -> Mitigated**)
- **Feature being evaluated:** Unauthenticated GitHub `/search/repositories` query construction and error diagnostics.
- **Input or scenario:** Ingestion previously sent `q="topic:llm OR topic:rag OR topic:transformers"` to GitHub's `/search/repositories` endpoint.
- **Expected result:** GitHub returns matching AI repositories (HTTP 200).
- **Actual result:** GitHub rejected the query with **`HTTP 422 Validation Failed`** (`"Logical operators only apply to text, not to qualifiers."`). Subsequently, `GitHubCollector` was updated to preserve HTTP error body details in diagnostics and `TEAM_PROVIDER_OPTIONS` was corrected to single `topic:` qualifiers (`topic:llm` for `applied-ml`, `topic:fastapi` for `dev-platform`), confirmed by regression test in `test_collectors.py` and live probe (`topic:fastapi` returning 2 repos).
- **Pass / Fail / Partial / Not Tested:** **Partial** (Historical Live Failure -> Mitigated; Multi-Topic Limitation Remains)
- **Explanation:**
  - **Root Cause:** GitHub's Search REST API does not support boolean `OR` across `topic:` qualifiers in the way free-text queries allow.
  - **Impact:** GitHub ingestion failed completely during multi-topic runs even while Hugging Face and Stack Exchange succeeded.
  - **Mitigation & Remaining Limitation:** Simplified team presets to single `topic:` qualifiers and improved 4xx error surfacing (`test_collectors.py` regression test added). Collecting multiple distinct topics per team in one ingestion click would require issuing multiple sequential search queries per run, which is not yet implemented to avoid unauthenticated rate-limit exhaustion (60 req/hr).

---

### Case `EVAL-14`: Test Suite `.env` State Leakage & Non-JWT RBAC Environment Coupling (**Observed Failure -> Partially Mitigated**)
- **Feature being evaluated:** Determinism and isolation of the backend automated test suite (`pytest`).
- **Input or scenario:** Run `pytest` locally when developer `.env` points to live Supabase (`active_providers == 2` in live DB vs. `3` expected in starter test, and strict auth env settings).
- **Expected result:** All unit/API tests run strictly against isolated mocks/in-memory stores regardless of local `.env`.
- **Actual result:**
  - **Previous Failure (Fixed):** `tests/test_api_starter.py::test_dashboard_aggregation_and_pagination_endpoints` previously failed (`assert 2 == 3` for `active_providers`, yielding 31 passed, 1 failed) because it hit live `.env` Supabase data. Fixed via `_build_isolated_client()` (`InMemoryDemoRepository` + empty `database_url`), bringing `pytest` to `33 passed`.
  - **Remaining Weakness (`backend/tests/test_rbac.py:19-59`):** Tests `test_member_cannot_access_admin_audit_or_ingestion_runs`, `test_admin_can_access_admin_audit_and_runs`, `test_manager_can_view_runs_but_cannot_trigger_ingestion`, and `test_org_and_team_isolation_enforced` still instantiate `TestClient(create_app())` without overriding `get_settings` or `get_repo_dep`.
- **Pass / Fail / Partial / Not Tested:** **Partial (Weak Test Isolation)**
- **Explanation:**
  - **Root Cause:** Direct `create_app()` calls load `backend/.env` if present on disk.
  - **Impact:** Passes cleanly in GitHub Actions (where no `.env` exists and demo fallback defaults apply), but can fail locally with `401` or live-DB dependency if `ENABLE_DEMO_SEED_FALLBACK=false` or `DATABASE_URL` is configured in local `backend/.env`.
  - **Mitigation / Limitation:** Documented here without altering existing test code; isolating `test_rbac.py` via FastAPI dependency overrides like `_build_isolated_client()` is recommended later.

---

### Case `EVAL-15`: Frontend Production Build Bundle Size & OAuth Redirect Origin (**Weak Build Metric + Operational Issue**)
- **Feature being evaluated:** Production frontend bundle (`vite build`) and PKCE OAuth redirect URL behavior (`frontend/src/services/supabaseAuth.js`).
- **Input or scenario:** Run `npm run build` in `frontend/` and deploy PKCE Google OAuth (`supabase.auth.signInWithOAuth`) behind Vercel (`https://progress-ai-insights-frontend.vercel.app/`).
- **Expected result:** Clean production bundle without chunk-size warnings, and OAuth redirects return to the active deployed origin rather than `localhost`.
- **Actual result:**
  - `vite build` succeeded (`497 modules transformed` in `7.05s`), but emitted a bundle-size warning: `dist/assets/index-ueTv_D1G.js 893.02 kB | gzip: 250.65 kB` (>500 kB single chunk).
  - Historical Vercel deployment issue observed by user: selecting a Google account redirected back to `localhost` (`ERR_CONNECTION_REFUSED`) until Supabase Site URL / Redirect URL allowlists matched the Vercel origin; frontend code already uses `${window.location.origin}/`.
- **Pass / Fail / Partial / Not Tested:** **Partial (Weak Build Warning + Manual OAuth Dependency)**
- **Explanation:**
  - **Root Cause & Impact:** Lack of manual Vite route/vendor chunk splitting (`manualChunks` for React/Recharts) produces an 893 kB JS bundle that slows initial cold-cache mobile loads. Separately, OAuth callback routing depends on external Supabase dashboard Redirect URL allowlists staying aligned with Vercel preview/production URLs; no automated Playwright/browser E2E test verifies live Google OAuth login.

---

### Case `EVAL-16`: Live PostgreSQL RLS (`auth.uid()`) & Migration `004` Cross-UUID Email Conflict (**Not Tested Automated / Live**)
- **Feature being evaluated:** Database-layer Row Level Security (`database/migrations/002_rls_policies.sql`) and Google OAuth user-provisioning trigger email-conflict exception (`database/migrations/004_auth_user_provisioning.sql`).
- **Input or scenario:** Execute SQL queries directly as authenticated Supabase user JWTs (`auth.uid()`) against `processed_data`, and trigger `AFTER INSERT ON auth.users` with an email already present in `public.user_profiles` under a different UUID.
- **Expected result:** RLS restricts `SELECT` to permitted organisation/team rows regardless of FastAPI logic; Migration `004` raises a clear PostgreSQL exception blocking silent profile hijacking or orphaned `auth.users` rows without transferring roles.
- **Actual result:** SQL syntax, constraints, and `SECURITY DEFINER` protections were reviewed statically; automated `pytest` does not connect to a live PostgreSQL instance to execute `auth.uid()` RLS sessions or Migration `004` triggers.
- **Pass / Fail / Partial / Not Tested:** **Not Tested**
- **Explanation:** Database migration scripts cannot be fully validated by Python mocks alone. Safe verification requires executing SQL transactions inside a non-production/staging Supabase SQL Editor or ephemeral PostgreSQL container with `auth` schema fixtures.

---

### Case `EVAL-17`: 3,000-User Concurrency & Multi-Team Ingestion Throughput (**Not Tested**)
- **Feature being evaluated:** Scalability design target of 3,000 expected users (connection pooling, pagination, rate-limit budgets).
- **Input or scenario:** Simulate concurrent dashboard reads and scheduled multi-team ingestion under target load.
- **Expected result:** Sub-second P95 dashboard read latency under pooled Postgres connections without exhausting GitHub/Hugging Face/Stack Exchange rate limits.
- **Actual result:** No load test (`k6`, `Locust`, etc.) has been executed against Render, Vercel, or Supabase.
- **Pass / Fail / Partial / Not Tested:** **Not Tested**
- **Explanation:** Current single-worker/free-tier hosting and unauthenticated GitHub rate limits (60 requests/hour without `GITHUB_TOKEN`) are architectural planning parameters, not measured load-test benchmarks.

---

## 4. Verification Summary & Remaining Manual Checks

### Verified Workspace Checks
- **Backend tests (`pytest` — executed in this pass):** `33 passed, 1 warning in 11.23s` (`pytest 9.2.0`, mocked providers/DB).
- **Frontend tests (`vitest` — executed in this pass):** `4 passed (4/4)` in `378ms` ([authAndApi.test.js](../frontend/src/services/__tests__/authAndApi.test.js)).
- **Prior workspace build & security scans (observed before this documentation pass):** `pip-audit -r requirements.txt` (`No known vulnerabilities found`), `npm audit --json` (`0` vulnerabilities across `180` dependencies), and `vite build` (succeeded with `>500 kB` chunk-size warning on `index-ueTv_D1G.js`, `893.02 kB`).
- **Manual RBAC matrix (`X-Demo-Persona`):** 7 verified API checks recorded in [`RBAC_TEST_RESULTS.md`](RBAC_TEST_RESULTS.md).
- **Live unauthenticated GitHub probe (observed prior to this documentation pass):** `GitHubCollector(per_page=2, max_pages=1).collect(search_query='topic:fastapi')` returned `2` live records.

### Recommended Manual Verification Steps
1. Verify live Google OAuth sign-in end-to-end on Vercel (`https://progress-ai-insights-frontend.vercel.app/`) with a test `member`, `manager`, and `admin` account and capture actual screenshots.
2. Execute a controlled rollback test in Supabase SQL Editor for Migration `004` (`004_auth_user_provisioning.sql`) to verify the duplicate-email different-UUID exception in live Postgres.
3. Verify direct Supabase PostgreSQL RLS (`002_rls_policies.sql`) by inspecting rows returned under a Member session vs. Admin session.
4. Optionally run an ingestion smoke test across both teams (`applied-ml` and `dev-platform`) as Admin and verify `processed_data` counts per `team_id`.
