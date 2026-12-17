# Supabase Setup Guide — PostgreSQL, Migrations & Google Auth

Follow these steps to connect your Supabase project to the **AI Engineering Insights Hub**.

---

## 1. Create Supabase Project & Collect Credentials

1. Create a project in [Supabase](https://supabase.com/).
2. From **Project Settings → API**, copy:
   - `Project URL` → `SUPABASE_URL` and `VITE_SUPABASE_URL`
   - `anon public` key → `SUPABASE_ANON_KEY` and `VITE_SUPABASE_ANON_KEY`
   - `service_role` key → `SUPABASE_SERVICE_ROLE_KEY` (**backend only — never expose to `frontend/` or commit to git**)
   - `JWT Secret` (under JWT Settings) → `SUPABASE_JWT_SECRET`
3. From **Project Settings → Database → Connection string (URI / Supavisor Transaction Pooler)**:
   - Copy the PostgreSQL connection string → `DATABASE_URL` (replace `[YOUR-PASSWORD]` with your DB password).

---

## 2. Run SQL Migrations in Exact Order

Open **Supabase Dashboard → SQL Editor** and execute the files in this exact order:

1. `database/migrations/001_initial_schema.sql` — Creates all 8 relational/JSONB tables, foreign keys, constraints, and indexes.
2. `database/migrations/002_rls_policies.sql` — Enables Row-Level Security and creates tenant/role policies.
3. `database/migrations/003_milestone2_pipeline_and_fixes.sql` — Adds `raw_data.processing_status` / `processing_error`, `uq_processed_raw_metric` deduplication index, multi-provider `ingestion_runs` columns, and corrective RLS policies on `user_roles` and `data_providers`.

### Choose Your Seed Script
- **For clean live ingestion (recommended for Milestone 2+ production/demo):**
  Run `database/seed/002_production_bootstrap.sql` (seeds only `data_providers` and the default organisation/teams, with zero fake/demo metrics).
- **For local/demo seed exploration only:**
  Run `database/seed/001_demo_seed.sql` (all sample rows are tagged `is_demo_seed = TRUE`).

### Verify Schema & Constraints in SQL Editor
```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

SELECT slug, status FROM public.data_providers ORDER BY slug;
```

---

## 3. Configure Google Sign-In (Supabase Auth)

1. In Google Cloud Console, create an OAuth 2.0 Web Client ID:
   - Authorized redirect URI: `https://<YOUR-SUPABASE-PROJECT-REF>.supabase.co/auth/v1/callback`
2. In **Supabase Dashboard → Authentication → Providers → Google**:
   - Enable Google and paste the Google Client ID and Client Secret.
3. In **Supabase Dashboard → Authentication → URL Configuration**:
   - Set **Site URL** to `http://localhost:5173` (and later add your Azure App Service URL to **Redirect URLs**).
4. After signing in once with Google, promote your user to `admin` in `user_profiles` and `user_roles` using their `auth.users.id`:
```sql
INSERT INTO public.user_profiles (id, organisation_id, default_team_id, email, full_name)
VALUES ('<AUTH_USER_UUID>', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'your@email.com', 'Your Name')
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.user_roles (user_id, organisation_id, team_id, role)
VALUES ('<AUTH_USER_UUID>', '11111111-1111-1111-1111-111111111111', NULL, 'admin')
ON CONFLICT DO NOTHING;
```

---

## 4. Configure Local `.env` Files

Create `backend/.env` (gitignored) from `.env.example`:
```ini
APP_ENV=development
ENABLE_DEMO_SEED_FALLBACK=false
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_ANON_KEY=<anon-key>
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_JWT_SECRET=<jwt-secret>
DATABASE_URL=postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres
GITHUB_TOKEN=<optional-github-pat>
```

Create `frontend/.env` (gitignored) if using Google sign-in locally:
```ini
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_SUPABASE_URL=https://<project-ref>.supabase.co
VITE_SUPABASE_ANON_KEY=<anon-key>
```
