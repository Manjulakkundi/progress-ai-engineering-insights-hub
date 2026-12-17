-- ============================================================================
-- Seed Script 002: Production Bootstrap (Providers & Default Tenant Only)
-- Use this script when initializing a live Supabase database that should ONLY
-- contain real ingested data (no demo raw_data or processed_data rows).
-- ============================================================================

INSERT INTO public.organisations (id, name, slug, description)
VALUES
    ('11111111-1111-1111-1111-111111111111', 'Default Engineering Organisation', 'default-org', 'Primary tenant for live ingested public API analytics')
ON CONFLICT (slug) DO NOTHING;

INSERT INTO public.teams (id, organisation_id, name, slug, focus_area)
VALUES
    ('aaaa1111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'Applied ML & LLMs', 'applied-ml', 'Open-weight LLMs, RAG frameworks, and model benchmarks'),
    ('aaaa2222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'Developer Platform', 'dev-platform', 'Python APIs, FastAPI tooling, and developer Q&A trends')
ON CONFLICT (organisation_id, slug) DO NOTHING;

INSERT INTO public.data_providers (id, slug, display_name, base_url, description, status)
VALUES
    ('e1111111-1111-1111-1111-111111111111', 'github', 'GitHub API', 'https://api.github.com', 'Public repository stars, forks, open issues, and engineering activity', 'pending'),
    ('e2222222-2222-2222-2222-222222222222', 'huggingface', 'Hugging Face API', 'https://huggingface.co/api', 'Public AI model downloads, likes, task metadata, and updates', 'pending'),
    ('e3333333-3333-3333-3333-333333333333', 'stackexchange', 'Stack Exchange API', 'https://api.stackexchange.com/2.3', 'AI and developer community questions, scores, views, and answers', 'pending')
ON CONFLICT (slug) DO NOTHING;
