# AI Working Log & Engineering Reflection

**Project:** AI Engineering Insights Hub (`Manjulakkundi/progress-ai-engineering-insights-hub`) | **Author:** Manjunath Lakkundi

---

## 1. AI Tools Used
I used Antigravity as an engineering assistant in small, milestone-driven steps across requirements breakdown, relational schema drafting, FastAPI/React scaffolding, bug investigation, documentation, and unit/API test authoring. I treated AI outputs as draft code and proposals: every change was reviewed file-by-file, verified locally with test runners or builds, and accepted only after checking security and schema constraints.

## 2. Key Human Decisions
- **Modular Monolith over Microservices:** Designed a single FastAPI backend (`collectors`, `processing`, `storage`, `auth`, `api`) maintainable by one developer without message-broker operational complexity.
- **Stack Selection:** Chose **React + Vite + Recharts** for an accessible responsive dashboard, **FastAPI + Pydantic** for typed validation and clean REST boundaries, and **Supabase PostgreSQL + Auth** to keep relational RBAC, Google OAuth, and `JSONB` raw storage in one managed engine.
- **Three Independent Public Providers:** Selected **GitHub REST API**, **Hugging Face Hub API**, and **Stack Exchange API** as distinct external ecosystems using public APIs and clearly flagged demo seed fixtures rather than proprietary company data.
- **Defense-in-Depth & Bronze/Silver Isolation:** Separated immutable `raw_data` from UTC-normalized `processed_data`, and enforced org/team scope in FastAPI dependencies plus database Row-Level Security (`002`/`003`) and least-privilege `'member'` provisioning (`004`).
- **Deployment Target:** Deployed on **Vercel** (SPA), **Render** (FastAPI), and **Supabase** (PostgreSQL/Auth) instead of early Azure App Service sketches.

## 3. Validation & Verification
- **Backend Automated Suite (`pytest`):** **35 passed, 1 pre-existing warning** (`StarletteDeprecationWarning` on `httpx`) covering collectors, UTC normalization, partial-failure retention, retry idempotency, RBAC/JWT (`HS256` + `ES256` JWKS), database failure (`503`), and `get_provider_stats()` regression tests.
- **Frontend Verification:** `vitest` (`4/4` tests in `authAndApi.test.js` covering Supabase PKCE auth and Bearer token/401/403 handling) and Vite production bundle builds (`vite build`).
- **Manual Dev-Harness RBAC Matrix:** Verified 7 Admin/Manager/Member scenarios via `X-Demo-Persona` in [`RBAC_TEST_RESULTS.md`](RBAC_TEST_RESULTS.md), confirming cross-team isolation (`Developer Platform` vs. `Applied ML & LLMs`).
- **CI Security & Quality Pipeline:** GitHub Actions ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) runs **Gitleaks** secret scanning, **pip-audit**, **npm audit**, `pytest`, `vitest`, and `npm run build` on every push and PR.

## 4. Challenges & Corrections
- **Non-Hex Seed UUIDs:** Milestone 1 seed SQL (`001_demo_seed.sql`) contained non-hex characters (`p`, `r`, `d`); caught during schema inspection and fixed with corrective migration `003`.
- **GitHub Search `HTTP 422`:** Unauthenticated `/search/repositories` rejected `topic:llm OR topic:rag OR topic:transformers`; fixed `TEAM_PROVIDER_OPTIONS` to single `topic:` qualifiers (`topic:llm`, `topic:fastapi`) and added 4xx detail surfacing.
- **OAuth Redirect to `localhost` on Vercel:** After deploying to Vercel, Google login redirected to `localhost` (`ERR_CONNECTION_REFUSED`) until Supabase Site URL and Redirect URLs were updated alongside `window.location.origin`.
- **Dependency Vulnerability (`PYSEC-2026-1845`):** `pip-audit` in CI flagged `pytest 8.4.2`; upgraded `pytest` to `>=9.0.3,<10.0.0` (verified with `pip-audit` reporting zero known vulnerabilities).
- **Provider `raw_count` Reporting (`EVAL-08`):** Code review revealed `PostgresRepository.get_provider_stats()` copied `processed_count` into `raw_count`; fixed using separate `processed_agg` and `raw_agg` CTEs plus two regression tests.

## 5. Known Limitations
- **Mocked Automated DB/HTTP Tests:** Automated `pytest` runs mock external APIs and database pools/cursors, so they do not execute the updated `get_provider_stats()` SQL against live Supabase PostgreSQL. Migration `004`'s trigger edge paths (such as cross-UUID email conflicts) have also not been comprehensively verified by automated live-database tests.
- **No Load Testing:** The 3,000-user scale target is an architectural design target only; no `k6`/`Locust` load test has been run.
- **External API & Free-Tier Constraints:** Unauthenticated GitHub (`60 req/hr`) and Stack Exchange quotas constrain refresh frequency; Render free tier spins down when idle; `vite build` emits a `>500 kB` chunk warning (`~893 kB`).

## 6. Personal Reflection
Using AI accelerated boilerplate, SQL schema design, and structured documentation, but every meaningful bug—from invalid seed UUIDs and GitHub `422` query rules to `get_provider_stats()` returning `processed_count` for `raw_count`—required human code inspection and skeptical testing. I learned never to mistake passing mocked tests for live production proof, to keep security boundaries (`require_roles`, server-side SQL scoping, dependency audits) verifiable in code and CI, and to document assumptions and gaps honestly.
