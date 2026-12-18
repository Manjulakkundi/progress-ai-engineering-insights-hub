import { getValidAccessToken } from './supabaseAuth.js';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function requestJson(
  path,
  { persona = 'member', useDemoPersona = false, method = 'GET', body } = {}
) {
  const headers = {
    'Content-Type': 'application/json',
  };

  const accessToken = await getValidAccessToken();
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  } else if (import.meta.env.DEV && useDemoPersona && persona) {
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
    throw new ApiError(detail, response.status);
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

export function fetchCurrentUser(authCtx) {
  return requestJson('/api/me', authCtx);
}

export function fetchOrganisations(authCtx) {
  return requestJson('/api/organisations', authCtx);
}

export function fetchTeams(authCtx, organisationId) {
  const qs = buildFilterQuery({ organisationId });
  return requestJson(`/api/teams${qs}`, authCtx);
}

export function fetchDashboardSummary(authCtx, filters) {
  return requestJson(`/api/dashboard/summary${buildFilterQuery(filters)}`, authCtx);
}

export function fetchProviderStats(authCtx, filters) {
  return requestJson(`/api/dashboard/provider-stats${buildFilterQuery(filters)}`, authCtx);
}

export function fetchDashboardTrends(authCtx, filters) {
  return requestJson(`/api/dashboard/trends${buildFilterQuery(filters)}`, authCtx);
}

export function fetchProviderStatuses(authCtx) {
  return requestJson('/api/providers/status', authCtx);
}

export function fetchIngestionRuns(authCtx, filters) {
  return requestJson(`/api/ingestion/runs${buildFilterQuery(filters)}`, authCtx);
}

export function fetchRecordsPaginated(authCtx, filters) {
  return requestJson(`/api/records${buildFilterQuery(filters)}`, authCtx);
}

export function triggerIngestion(authCtx, { provider, organisationId, teamId } = {}) {
  return requestJson('/api/ingestion/trigger', {
    ...authCtx,
    method: 'POST',
    body: {
      provider: provider || null,
      organisation_id: organisationId || null,
      team_id: teamId || null,
    },
  });
}
