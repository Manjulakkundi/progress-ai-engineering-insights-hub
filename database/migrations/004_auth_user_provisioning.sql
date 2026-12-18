-- ============================================================================
-- Migration 004: Automatic Supabase Auth User Provisioning (Stage 1)
-- Target: Supabase PostgreSQL 15+
-- Purpose:
--   - Automatically provision a row in public.user_profiles and a lowest-
--     privilege 'member' role in public.user_roles whenever a new user signs
--     up / signs in via Google (Supabase Auth INSERT into auth.users).
--
-- Security Invariants:
--   1. Runs as SECURITY DEFINER with `SET search_path = public` so auth triggers
--      can write to public schema tables regardless of caller search_path.
--   2. NEVER trusts role, organisation_id, or team_id from Google/OAuth
--      raw_user_meta_data or raw_app_meta_data.
--   3. NEVER grants 'admin' or 'manager' automatically; every newly provisioned
--      user receives only 'member' on the default organisation & team.
--   4. Safe against duplicate provisioning and preserves existing demo users
--      and existing database records.
--
-- Prerequisites:
--   - Migrations 001, 002, and 003 must already be applied.
--   - Default organisation ('11111111-1111-1111-1111-111111111111') and
--     default team ('aaaa2222-2222-2222-2222-222222222222', Developer Platform)
--     must exist (created by 002_production_bootstrap.sql or 001_demo_seed.sql).
-- ============================================================================

CREATE OR REPLACE FUNCTION public.handle_new_auth_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_default_org_id  CONSTANT UUID := '11111111-1111-1111-1111-111111111111'::UUID;
    v_default_team_id CONSTANT UUID := 'aaaa2222-2222-2222-2222-222222222222'::UUID;
    v_email           TEXT;
    v_full_name       TEXT;
    v_avatar_url      TEXT;
BEGIN
    -- Safely resolve email (public.user_profiles.email is NOT NULL UNIQUE)
    v_email := COALESCE(
        NULLIF(BTRIM(NEW.email), ''),
        NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'email'), ''),
        NEW.id::TEXT || '@users.noreply.local'
    );

    -- Safely resolve display name from Google OAuth metadata or email local-part
    v_full_name := COALESCE(
        NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'full_name'), ''),
        NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'name'), ''),
        NULLIF(BTRIM(SPLIT_PART(v_email, '@', 1)), ''),
        'Authenticated User'
    );

    -- Optional avatar URL from Google OAuth metadata
    v_avatar_url := COALESCE(
        NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'avatar_url'), ''),
        NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'picture'), '')
    );

    -- Detect cross-UUID email conflicts explicitly instead of silently skipping:
    -- prevents creating an orphaned auth.users account with no matching profile,
    -- never transfers existing profile IDs/roles, and preserves existing rows.
    IF EXISTS (
        SELECT 1
        FROM public.user_profiles up
        WHERE LOWER(up.email) = LOWER(v_email)
          AND up.id <> NEW.id
    ) THEN
        RAISE EXCEPTION
            'Email % is already associated with another application profile and requires administrator reconciliation.',
            v_email
            USING ERRCODE = 'unique_violation';
    END IF;

    -- Provision profile idempotently for NEW.id; safe on duplicate trigger runs
    INSERT INTO public.user_profiles (
        id,
        organisation_id,
        default_team_id,
        email,
        full_name,
        avatar_url,
        is_active
    )
    VALUES (
        NEW.id,
        v_default_org_id,
        v_default_team_id,
        v_email,
        v_full_name,
        v_avatar_url,
        TRUE
    )
    ON CONFLICT (id) DO NOTHING;

    -- Assign lowest-privilege 'member' role only if this user profile exists
    -- for NEW.id and has no existing role in the default organisation.
    IF EXISTS (SELECT 1 FROM public.user_profiles WHERE id = NEW.id) THEN
        INSERT INTO public.user_roles (
            user_id,
            organisation_id,
            team_id,
            role
        )
        SELECT
            NEW.id,
            v_default_org_id,
            v_default_team_id,
            'member'
        WHERE NOT EXISTS (
            SELECT 1
            FROM public.user_roles ur
            WHERE ur.user_id = NEW.id
              AND ur.organisation_id = v_default_org_id
        )
        ON CONFLICT DO NOTHING;
    END IF;

    RETURN NEW;
END;
$$;

-- Prevent direct execution of the trigger helper from public/unprivileged roles
REVOKE ALL ON FUNCTION public.handle_new_auth_user() FROM PUBLIC;

-- Replace trigger safely if migration is re-run
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;

CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_auth_user();
