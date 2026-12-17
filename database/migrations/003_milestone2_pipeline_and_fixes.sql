-- ============================================================================
-- Migration 003: Milestone 2 Pipeline Hardening & Corrective Schema Fixes
-- Target: Supabase PostgreSQL 15+
-- Notes:
--   1. Adds processing_status & processing_error to raw_data so failed
--      normalizations never discard raw payloads and errors are auditable.
--   2. Adds uq_processed_raw_metric on processed_data so retries/reprocessing
--      cannot insert duplicate processed metrics.
--   3. Adds batch_id, provider_results (JSONB), and nullable provider_id on
--      ingestion_runs to support multi-provider runs with per-provider status.
--   4. Hardens RLS helper functions (search_path) and adds missing SELECT
--      policies on user_roles and data_providers.
-- ============================================================================

-- 1. Raw Data processing audit columns
ALTER TABLE public.raw_data
    ADD COLUMN IF NOT EXISTS processing_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (processing_status IN ('pending', 'processed', 'failed', 'skipped'));

ALTER TABLE public.raw_data
    ADD COLUMN IF NOT EXISTS processing_error TEXT;

CREATE INDEX IF NOT EXISTS idx_raw_data_processing_status
    ON public.raw_data (processing_status, fetched_at DESC);

-- 2. Processed Data deduplication constraint (safe idempotent retries)
CREATE UNIQUE INDEX IF NOT EXISTS uq_processed_raw_metric
    ON public.processed_data (raw_data_id, metric_name, entity_key);

-- 3. Ingestion Runs multi-provider support
ALTER TABLE public.ingestion_runs
    ALTER COLUMN provider_id DROP NOT NULL;

ALTER TABLE public.ingestion_runs
    ADD COLUMN IF NOT EXISTS batch_id UUID;

ALTER TABLE public.ingestion_runs
    ADD COLUMN IF NOT EXISTS provider_results JSONB NOT NULL DEFAULT '{}'::JSONB;

CREATE INDEX IF NOT EXISTS idx_ingestion_runs_batch_id
    ON public.ingestion_runs (batch_id);

-- 4. Corrective RLS hardening (search_path + missing user_roles/data_providers policies)
CREATE OR REPLACE FUNCTION public.is_app_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role = 'admin'
    );
$$;

CREATE OR REPLACE FUNCTION public.current_user_org_id()
RETURNS UUID
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT up.organisation_id
    FROM public.user_profiles up
    WHERE up.id = auth.uid()
    LIMIT 1;
$$;

DROP POLICY IF EXISTS user_roles_select_policy ON public.user_roles;
CREATE POLICY user_roles_select_policy ON public.user_roles
FOR SELECT
USING (
    user_id = auth.uid()
    OR public.is_app_admin()
);

ALTER TABLE public.data_providers ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS data_providers_select_policy ON public.data_providers;
CREATE POLICY data_providers_select_policy ON public.data_providers
FOR SELECT
USING (auth.uid() IS NOT NULL);
