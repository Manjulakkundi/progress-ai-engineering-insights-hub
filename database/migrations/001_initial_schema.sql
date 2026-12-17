-- ============================================================================
-- Migration 001: Initial Relational Schema for AI Engineering Insights Hub
-- Target: Supabase PostgreSQL 15+
-- Notes:
--   - Raw external payloads (raw_data) are strictly separated from cleaned
--     analytics metrics (processed_data).
--   - Multi-tenant scoping uses organisation_id and nullable team_id
--     (NULL team_id represents organisation-wide shared benchmarks).
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ----------------------------------------------------------------------------
-- 1. Organisations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.organisations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    slug            TEXT NOT NULL UNIQUE,
    description     TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 2. Teams (belong to an Organisation)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.teams (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organisation_id UUID NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    slug            TEXT NOT NULL,
    focus_area      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_teams_org_slug UNIQUE (organisation_id, slug)
);

CREATE INDEX IF NOT EXISTS idx_teams_organisation_id
    ON public.teams (organisation_id);

-- ----------------------------------------------------------------------------
-- 3. User Profiles (linked to Supabase auth.users UUID when deployed)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_profiles (
    id              UUID PRIMARY KEY, -- matches auth.users.id in Supabase
    organisation_id UUID NOT NULL REFERENCES public.organisations(id) ON DELETE RESTRICT,
    default_team_id UUID REFERENCES public.teams(id) ON DELETE SET NULL,
    email           TEXT NOT NULL UNIQUE,
    full_name       TEXT NOT NULL,
    avatar_url      TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    last_seen_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_profiles_org_team
    ON public.user_profiles (organisation_id, default_team_id);

-- ----------------------------------------------------------------------------
-- 4. User Roles (Admin, Manager, Member)
--    Admin: platform-wide or org-wide governance
--    Manager: owns a specific team within an organisation
--    Member: standard read/export user scoped to team + org shared data
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.user_roles (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES public.user_profiles(id) ON DELETE CASCADE,
    organisation_id UUID NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    team_id         UUID REFERENCES public.teams(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('admin', 'manager', 'member')),
    granted_by      UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Manager role must always be bound to a specific team
    CONSTRAINT chk_manager_requires_team CHECK (
        role <> 'manager' OR team_id IS NOT NULL
    )
);

CREATE INDEX IF NOT EXISTS idx_user_roles_user_org_team
    ON public.user_roles (user_id, organisation_id, team_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_user_roles_scope
    ON public.user_roles (user_id, organisation_id, COALESCE(team_id, '00000000-0000-0000-0000-000000000000'::UUID), role);

-- ----------------------------------------------------------------------------
-- 5. Data Providers (GitHub, Hugging Face, Stack Exchange)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.data_providers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug            TEXT NOT NULL UNIQUE CHECK (slug IN ('github', 'huggingface', 'stackexchange')),
    display_name    TEXT NOT NULL,
    base_url        TEXT NOT NULL,
    description     TEXT,
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('healthy', 'degraded', 'error', 'pending')),
    last_refresh_at TIMESTAMPTZ,
    is_enabled      BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ----------------------------------------------------------------------------
-- 6. Ingestion Runs (Audit trail for automated & manual provider refreshes)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.ingestion_runs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    provider_id         UUID NOT NULL REFERENCES public.data_providers(id) ON DELETE RESTRICT,
    organisation_id     UUID NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    team_id             UUID REFERENCES public.teams(id) ON DELETE SET NULL,
    triggered_by        UUID REFERENCES public.user_profiles(id) ON DELETE SET NULL,
    trigger_type        TEXT NOT NULL CHECK (trigger_type IN ('scheduled', 'manual', 'seed')),
    status              TEXT NOT NULL CHECK (status IN ('running', 'completed', 'partial', 'failed')),
    records_collected   INTEGER NOT NULL DEFAULT 0 CHECK (records_collected >= 0),
    records_processed   INTEGER NOT NULL DEFAULT 0 CHECK (records_processed >= 0),
    error_message       TEXT,
    started_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at        TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_provider_latest
    ON public.ingestion_runs (provider_id, started_at DESC);

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_org_team
    ON public.ingestion_runs (organisation_id, team_id, started_at DESC);

-- ----------------------------------------------------------------------------
-- 7. Raw Data (Immutable Bronze Layer — untrusted external JSON payloads)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.raw_data (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ingestion_run_id    UUID NOT NULL REFERENCES public.ingestion_runs(id) ON DELETE CASCADE,
    provider_id         UUID NOT NULL REFERENCES public.data_providers(id) ON DELETE RESTRICT,
    organisation_id     UUID NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    team_id             UUID REFERENCES public.teams(id) ON DELETE SET NULL,
    source_endpoint     TEXT NOT NULL,
    external_entity_id  TEXT,
    http_status         INTEGER NOT NULL CHECK (http_status BETWEEN 100 AND 599),
    payload_hash        TEXT NOT NULL,
    payload             JSONB NOT NULL,
    is_demo_seed        BOOLEAN NOT NULL DEFAULT FALSE,
    fetched_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_raw_data_run_id
    ON public.raw_data (ingestion_run_id);

CREATE INDEX IF NOT EXISTS idx_raw_data_provider_fetched
    ON public.raw_data (provider_id, fetched_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS uq_raw_data_dedup
    ON public.raw_data (
        provider_id,
        organisation_id,
        COALESCE(team_id, '00000000-0000-0000-0000-000000000000'::UUID),
        payload_hash
    );

-- ----------------------------------------------------------------------------
-- 8. Processed Data (Silver/Gold Layer — cleaned, typed metrics for UI)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.processed_data (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    raw_data_id         UUID NOT NULL REFERENCES public.raw_data(id) ON DELETE CASCADE,
    provider_id         UUID NOT NULL REFERENCES public.data_providers(id) ON DELETE RESTRICT,
    organisation_id     UUID NOT NULL REFERENCES public.organisations(id) ON DELETE CASCADE,
    team_id             UUID REFERENCES public.teams(id) ON DELETE SET NULL,
    metric_category     TEXT NOT NULL CHECK (
        metric_category IN ('repository_activity', 'model_adoption', 'community_qa')
    ),
    metric_name         TEXT NOT NULL,
    entity_key          TEXT NOT NULL,
    entity_name         TEXT NOT NULL,
    metric_value        NUMERIC(18, 4) NOT NULL,
    unit                TEXT NOT NULL DEFAULT 'count',
    dimensions          JSONB NOT NULL DEFAULT '{}'::JSONB,
    is_demo_seed        BOOLEAN NOT NULL DEFAULT FALSE,
    recorded_at         TIMESTAMPTZ NOT NULL,
    processed_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Primary dashboard query index (org + team + time window)
CREATE INDEX IF NOT EXISTS idx_processed_org_team_recorded
    ON public.processed_data (organisation_id, team_id, recorded_at DESC);

-- Provider & category breakdown index
CREATE INDEX IF NOT EXISTS idx_processed_provider_category
    ON public.processed_data (provider_id, metric_category, recorded_at DESC);

-- GIN index for tag/language/pipeline filtering in dimensions JSONB
CREATE INDEX IF NOT EXISTS idx_processed_dimensions_gin
    ON public.processed_data USING GIN (dimensions);
