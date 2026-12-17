-- ============================================================================
-- Migration 002: Row-Level Security (RLS) Policies
-- Purpose: Enforce organisation-, team-, and role-level segmentation at the
--          database layer so frontend checks are never the sole security gate.
-- ============================================================================

-- Enable RLS on tenant-scoped tables
ALTER TABLE public.organisations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.teams ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ingestion_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.raw_data ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.processed_data ENABLE ROW LEVEL SECURITY;

-- Helper: Check if current authenticated user holds 'admin' role
CREATE OR REPLACE FUNCTION public.is_app_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role = 'admin'
    );
$$;

-- Helper: Return current user's organisation_id
CREATE OR REPLACE FUNCTION public.current_user_org_id()
RETURNS UUID
LANGUAGE SQL
STABLE
SECURITY DEFINER
AS $$
    SELECT up.organisation_id
    FROM public.user_profiles up
    WHERE up.id = auth.uid()
    LIMIT 1;
$$;

-- 1. Organisations: Admins see all; others see only their own organisation
CREATE POLICY orgs_select_policy ON public.organisations
FOR SELECT
USING (
    public.is_app_admin()
    OR id = public.current_user_org_id()
);

-- 2. Teams: Admins see all; Managers/Members see teams in their organisation
CREATE POLICY teams_select_policy ON public.teams
FOR SELECT
USING (
    public.is_app_admin()
    OR organisation_id = public.current_user_org_id()
);

-- 3. User Profiles: Users see own profile; Managers see team; Admins see all
CREATE POLICY profiles_select_policy ON public.user_profiles
FOR SELECT
USING (
    id = auth.uid()
    OR public.is_app_admin()
    OR EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role = 'manager'
          AND ur.team_id = user_profiles.default_team_id
    )
);

-- 4. Processed Data:
--    - Admins: all rows
--    - Managers & Members: rows in their organisation where team_id is NULL
--      (org-wide shared benchmarks) OR team_id matches their assigned role/default team
CREATE POLICY processed_data_select_policy ON public.processed_data
FOR SELECT
USING (
    public.is_app_admin()
    OR (
        organisation_id = public.current_user_org_id()
        AND (
            team_id IS NULL
            OR team_id = (
                SELECT default_team_id FROM public.user_profiles WHERE id = auth.uid()
            )
            OR EXISTS (
                SELECT 1
                FROM public.user_roles ur
                WHERE ur.user_id = auth.uid()
                  AND ur.team_id = processed_data.team_id
            )
        )
    )
);

-- 5. Raw Data: Restricted to Admins only (untrusted external JSON audit layer)
CREATE POLICY raw_data_admin_only_policy ON public.raw_data
FOR SELECT
USING (public.is_app_admin());

-- 6. Ingestion Runs: Admins see all; Managers see runs for their team/org
CREATE POLICY ingestion_runs_select_policy ON public.ingestion_runs
FOR SELECT
USING (
    public.is_app_admin()
    OR (
        organisation_id = public.current_user_org_id()
        AND EXISTS (
            SELECT 1
            FROM public.user_roles ur
            WHERE ur.user_id = auth.uid()
              AND ur.role IN ('admin', 'manager')
              AND (ur.team_id IS NULL OR ur.team_id = ingestion_runs.team_id)
        )
    )
);
