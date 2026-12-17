-- ============================================================================
-- Seed Script 001: Clearly Labelled Demonstration Seed Data
-- IMPORTANT: These records represent public-API demonstration fixtures and
-- synthetic tenant/role accounts for local development & assessor testing.
-- They are NOT internal Progress Software company data.
-- Corrective Note (M2): Replaced non-hex prefix letters ('p','r','d') with
-- valid hexadecimal UUIDs (0-9, a-f) so Postgres/Supabase accepts all rows.
-- ============================================================================

-- 1. Organisations
INSERT INTO public.organisations (id, name, slug, description)
VALUES
    ('11111111-1111-1111-1111-111111111111', 'Progress AI Lab (Demo)', 'progress-ai-lab-demo', 'Demonstration organisation tracking public AI engineering ecosystems'),
    ('22222222-2222-2222-2222-222222222222', 'Partner OSS Sandbox (Demo)', 'partner-oss-sandbox-demo', 'Secondary demonstration tenant for multi-organisation isolation verification')
ON CONFLICT (slug) DO NOTHING;

-- 2. Teams
INSERT INTO public.teams (id, organisation_id, name, slug, focus_area)
VALUES
    ('aaaa1111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'Applied ML & LLMs', 'applied-ml', 'Open-weight LLMs, RAG frameworks, and model benchmarks'),
    ('aaaa2222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'Developer Platform', 'dev-platform', 'Python APIs, FastAPI tooling, and developer Q&A trends'),
    ('bbbb1111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222', 'Ecosystem Research', 'ecosystem-research', 'Cross-org tenant isolation benchmark team')
ON CONFLICT (organisation_id, slug) DO NOTHING;

-- 3. Demo User Profiles (Admin, Manager, Member)
INSERT INTO public.user_profiles (id, organisation_id, default_team_id, email, full_name)
VALUES
    ('90000000-0000-0000-0000-000000000001', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'demo-admin@example.com', 'Alex Admin (Demo)'),
    ('90000000-0000-0000-0000-000000000002', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'demo-manager@example.com', 'Morgan Manager (Demo)'),
    ('90000000-0000-0000-0000-000000000003', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', 'demo-member@example.com', 'Sam Member (Demo)')
ON CONFLICT (email) DO NOTHING;

-- 4. User Roles
INSERT INTO public.user_roles (user_id, organisation_id, team_id, role)
VALUES
    ('90000000-0000-0000-0000-000000000001', '11111111-1111-1111-1111-111111111111', NULL, 'admin'),
    ('90000000-0000-0000-0000-000000000002', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'manager'),
    ('90000000-0000-0000-0000-000000000003', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', 'member')
ON CONFLICT DO NOTHING;

-- 5. Data Providers (Valid hex UUIDs: e111..., e222..., e333...)
INSERT INTO public.data_providers (id, slug, display_name, base_url, description, status, last_refresh_at)
VALUES
    ('e1111111-1111-1111-1111-111111111111', 'github', 'GitHub API', 'https://api.github.com', 'Public repository stars, forks, open issues, and release cadence', 'healthy', NOW() - INTERVAL '45 minutes'),
    ('e2222222-2222-2222-2222-222222222222', 'huggingface', 'Hugging Face API', 'https://huggingface.co/api', 'Public AI model downloads, likes, and pipeline classifications', 'healthy', NOW() - INTERVAL '50 minutes'),
    ('e3333333-3333-3333-3333-333333333333', 'stackexchange', 'Stack Exchange API', 'https://api.stackexchange.com/2.3', 'Developer Q&A activity across AI and backend engineering tags', 'healthy', NOW() - INTERVAL '55 minutes')
ON CONFLICT (slug) DO NOTHING;

-- 6. Seed Ingestion Runs (Valid hex UUIDs: f111..., f222..., f333...)
INSERT INTO public.ingestion_runs (id, provider_id, organisation_id, team_id, triggered_by, trigger_type, status, records_collected, records_processed, started_at, completed_at)
VALUES
    ('f1111111-1111-1111-1111-111111111111', 'e1111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', '90000000-0000-0000-0000-000000000001', 'seed', 'completed', 2, 2, NOW() - INTERVAL '46 minutes', NOW() - INTERVAL '45 minutes'),
    ('f2222222-2222-2222-2222-222222222222', 'e2222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', '90000000-0000-0000-0000-000000000001', 'seed', 'completed', 2, 2, NOW() - INTERVAL '51 minutes', NOW() - INTERVAL '50 minutes'),
    ('f3333333-3333-3333-3333-333333333333', 'e3333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', '90000000-0000-0000-0000-000000000001', 'seed', 'completed', 2, 2, NOW() - INTERVAL '56 minutes', NOW() - INTERVAL '55 minutes')
ON CONFLICT (id) DO NOTHING;

-- 7. Seed Raw Data (Valid hex UUIDs: c111..., Marked explicitly as is_demo_seed = TRUE)
INSERT INTO public.raw_data (id, ingestion_run_id, provider_id, organisation_id, team_id, source_endpoint, external_entity_id, http_status, payload_hash, payload, is_demo_seed, processing_status, fetched_at)
VALUES
    ('c1111111-1111-1111-1111-111111111111', 'f1111111-1111-1111-1111-111111111111', 'e1111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', '/repos/langchain-ai/langchain', 'langchain-ai/langchain', 200, 'demo-hash-gh-1', '{"full_name": "langchain-ai/langchain", "stargazers_count": 102400, "open_issues_count": 640, "language": "Python", "demo_seed": true}'::JSONB, TRUE, 'processed', NOW() - INTERVAL '45 minutes'),
    ('c1111112-1111-1111-1111-111111111111', 'f1111111-1111-1111-1111-111111111111', 'e1111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', '/repos/fastapi/fastapi', 'fastapi/fastapi', 200, 'demo-hash-gh-2', '{"full_name": "fastapi/fastapi", "stargazers_count": 82500, "open_issues_count": 185, "language": "Python", "demo_seed": true}'::JSONB, TRUE, 'processed', NOW() - INTERVAL '45 minutes'),
    ('c2222221-2222-2222-2222-222222222222', 'f2222222-2222-2222-2222-222222222222', 'e2222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', '/api/models/BAAI/bge-large-en-v1.5', 'BAAI/bge-large-en-v1.5', 200, 'demo-hash-hf-1', '{"id": "BAAI/bge-large-en-v1.5", "downloads": 4120000, "likes": 1480, "pipeline_tag": "feature-extraction", "demo_seed": true}'::JSONB, TRUE, 'processed', NOW() - INTERVAL '50 minutes'),
    ('c2222222-2222-2222-2222-222222222222', 'f2222222-2222-2222-2222-222222222222', 'e2222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', '/api/models/sentence-transformers/all-MiniLM-L6-v2', 'sentence-transformers/all-MiniLM-L6-v2', 200, 'demo-hash-hf-2', '{"id": "sentence-transformers/all-MiniLM-L6-v2", "downloads": 28500000, "likes": 3120, "pipeline_tag": "sentence-similarity", "demo_seed": true}'::JSONB, TRUE, 'processed', NOW() - INTERVAL '50 minutes'),
    ('c3333331-3333-3333-3333-333333333333', 'f3333333-3333-3333-3333-333333333333', 'e3333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', '/2.3/tags/fastapi/info', 'tag:fastapi', 200, 'demo-hash-se-1', '{"tag": "fastapi", "question_count": 14820, "answered_rate": 0.78, "demo_seed": true}'::JSONB, TRUE, 'processed', NOW() - INTERVAL '55 minutes'),
    ('c3333332-3333-3333-3333-333333333333', 'f3333333-3333-3333-3333-333333333333', 'e3333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', '/2.3/tags/langchain/info', 'tag:langchain', 200, 'demo-hash-se-2', '{"tag": "langchain", "question_count": 4690, "answered_rate": 0.64, "demo_seed": true}'::JSONB, TRUE, 'processed', NOW() - INTERVAL '55 minutes')
ON CONFLICT DO NOTHING;

-- 8. Seed Processed Data (Normalized analytics rows)
INSERT INTO public.processed_data (raw_data_id, provider_id, organisation_id, team_id, metric_category, metric_name, entity_key, entity_name, metric_value, unit, dimensions, is_demo_seed, recorded_at)
VALUES
    ('c1111111-1111-1111-1111-111111111111', 'e1111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'repository_activity', 'stargazers_count', 'langchain-ai/langchain', 'LangChain', 102400, 'stars', '{"language": "Python", "open_issues": 640}'::JSONB, TRUE, NOW() - INTERVAL '45 minutes'),
    ('c1111112-1111-1111-1111-111111111111', 'e1111111-1111-1111-1111-111111111111', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', 'repository_activity', 'stargazers_count', 'fastapi/fastapi', 'FastAPI', 82500, 'stars', '{"language": "Python", "open_issues": 185}'::JSONB, TRUE, NOW() - INTERVAL '45 minutes'),
    ('c2222221-2222-2222-2222-222222222222', 'e2222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'model_adoption', 'monthly_downloads', 'BAAI/bge-large-en-v1.5', 'BGE Large EN v1.5', 4120000, 'downloads', '{"pipeline_tag": "feature-extraction", "likes": 1480}'::JSONB, TRUE, NOW() - INTERVAL '50 minutes'),
    ('c2222222-2222-2222-2222-222222222222', 'e2222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'model_adoption', 'monthly_downloads', 'sentence-transformers/all-MiniLM-L6-v2', 'all-MiniLM-L6-v2', 28500000, 'downloads', '{"pipeline_tag": "sentence-similarity", "likes": 3120}'::JSONB, TRUE, NOW() - INTERVAL '50 minutes'),
    ('c3333331-3333-3333-3333-333333333333', 'e3333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'aaaa2222-2222-2222-2222-222222222222', 'community_qa', 'question_count', 'tag:fastapi', 'FastAPI Q&A', 14820, 'questions', '{"tag": "fastapi", "answered_rate": 0.78}'::JSONB, TRUE, NOW() - INTERVAL '55 minutes'),
    ('c3333332-3333-3333-3333-333333333333', 'e3333333-3333-3333-3333-333333333333', '11111111-1111-1111-1111-111111111111', 'aaaa1111-1111-1111-1111-111111111111', 'community_qa', 'question_count', 'tag:langchain', 'LangChain Q&A', 4690, 'questions', '{"tag": "langchain", "answered_rate": 0.64}'::JSONB, TRUE, NOW() - INTERVAL '55 minutes')
ON CONFLICT DO NOTHING;
