-- ============================================================================
-- Analytics Queries: Required JOIN and Aggregation Demonstrations
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Query 1 (Multi-Table JOIN):
-- Retrieve cleaned metrics enriched with organisation, team, provider status,
-- and raw payload source endpoint for the dashboard explorer table.
-- ----------------------------------------------------------------------------
SELECT
    pd.id AS metric_id,
    o.name AS organisation_name,
    COALESCE(t.name, 'Organisation-Wide') AS team_name,
    dp.display_name AS provider_name,
    dp.status AS provider_status,
    pd.metric_category,
    pd.entity_key,
    pd.entity_name,
    pd.metric_name,
    pd.metric_value,
    pd.unit,
    pd.dimensions,
    rd.source_endpoint,
    pd.is_demo_seed,
    pd.recorded_at
FROM public.processed_data pd
INNER JOIN public.organisations o
    ON o.id = pd.organisation_id
LEFT JOIN public.teams t
    ON t.id = pd.team_id
INNER JOIN public.data_providers dp
    ON dp.id = pd.provider_id
INNER JOIN public.raw_data rd
    ON rd.id = pd.raw_data_id
WHERE o.slug = 'progress-ai-lab-demo'
ORDER BY pd.recorded_at DESC, pd.metric_value DESC
LIMIT 50;

-- ----------------------------------------------------------------------------
-- Query 2 (Aggregation + JOIN):
-- Summarize processed metrics and ingestion health per provider and team
-- for Overview KPI cards and Provider Status monitoring.
-- ----------------------------------------------------------------------------
SELECT
    o.name AS organisation_name,
    COALESCE(t.name, 'All Teams') AS team_name,
    dp.slug AS provider_slug,
    dp.display_name AS provider_name,
    dp.status AS current_provider_status,
    COUNT(pd.id) AS total_metrics_count,
    ROUND(AVG(pd.metric_value), 2) AS avg_metric_value,
    MAX(pd.metric_value) AS peak_metric_value,
    MAX(pd.recorded_at) AS latest_metric_timestamp
FROM public.data_providers dp
LEFT JOIN public.processed_data pd
    ON pd.provider_id = dp.id
LEFT JOIN public.organisations o
    ON o.id = pd.organisation_id
LEFT JOIN public.teams t
    ON t.id = pd.team_id
GROUP BY
    o.name,
    t.name,
    dp.slug,
    dp.display_name,
    dp.status
ORDER BY o.name NULLS LAST, dp.slug;
