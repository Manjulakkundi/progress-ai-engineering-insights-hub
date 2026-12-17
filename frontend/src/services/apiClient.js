import { getStoredAccessToken } from './supabaseAuth.js';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function requestJson(path, { persona = 'admin', method = 'GET', body } = {}) {
  const headers = {
    'Content-Type': 'application/json',
  };

  const accessToken = getStoredAccessToken();
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  } else if (import.meta.env.DEV && persona) {
    headers['X-Demo-Persona'] = persona;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const payload = await response.json();
      if (payload?.detail) {
        detail = payload.detail;
      }
    } catch {
      // Preserve HTTP status message when response is not JSON
    }
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

function buildFilterQuery(filters = {}) {
  const params = new URLSearchParams();
  if (filters.organisationId) params.set('organisation_id', filters.organisationId);
  if (filters.teamId) params.set('team_id', filters.teamId);
  if (filters.provider) params.set('provider', filters.provider);
  if (filters.dateFrom) params.set('date_from', `${filters.dateFrom}T00:00:00Z`);
  if (filters.dateTo) params.set('date_to', `${filters.dateTo}T23:59:59Z`);
  if (filters.search) params.set('search', filters.search);
  if (filters.page) params.set('page', String(filters.page));
  if (filters.pageSize) params.set('page_size', String(filters.pageSize));
  const qs = params.toString();
  return qs ? `?${qs}` : '';
}

export function fetchCurrentUser(persona) {
  return requestJson('/api/me', { persona });
}

export function fetchOrganisations(persona) {
  return requestJson('/api/organisations', { persona });
}

export function fetchTeams(persona, organisationId) {
  const qs = buildFilterQuery({ organisationId });
  return requestJson(`/api/teams${qs}`, { persona });
}

export function fetchDashboardSummary(persona, filters) {
  return requestJson(`/api/dashboard/summary${buildFilterQuery(filters)}`, { persona });
}

export function fetchProviderStats(persona, filters) {
  return requestJson(`/api/dashboard/provider-stats${buildFilterQuery(filters)}`, { persona });
}

export function fetchDashboardTrends(persona, filters) {
  return requestJson(`/api/dashboard/trends${buildFilterQuery(filters)}`, { persona });
}

export function fetchProviderStatuses(persona) {
  return requestJson('/api/providers/status', { persona });
}

export function fetchIngestionRuns(persona, filters) {
  return requestJson(`/api/ingestion/runs${buildFilterQuery(filters)}`, { persona });
}

export function fetchRecordsPaginated(persona, filters) {
  return requestJson(`/api/records${buildFilterQuery(filters)}`, { persona });
}

export function triggerIngestion(persona, { provider, organisationId, teamId } = {}) {
  return requestJson('/api/ingestion/trigger', {
    persona,
    method: 'POST',
    body: {
      provider: provider || null,
      organisation_id: organisationId || null,
      team_id: teamId || null,
    },
  });
}
