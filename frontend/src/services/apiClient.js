const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function requestJson(path, { persona = 'admin', method = 'GET' } = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      'X-Demo-Persona': persona,
    },
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (body?.detail) {
        detail = body.detail;
      }
    } catch {
      // Keep default status error message if body is not JSON
    }
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

export function fetchCurrentUser(persona) {
  return requestJson('/api/v1/me', { persona });
}

export function fetchOrganisations(persona) {
  return requestJson('/api/v1/organisations', { persona });
}

export function fetchTeams(persona, organisationId) {
  const params = new URLSearchParams();
  if (organisationId) params.set('organisation_id', organisationId);
  const query = params.toString();
  return requestJson(`/api/v1/teams${query ? `?${query}` : ''}`, { persona });
}

export function fetchOverview(persona, { organisationId, teamId, provider } = {}) {
  const params = new URLSearchParams();
  if (organisationId) params.set('organisation_id', organisationId);
  if (teamId) params.set('team_id', teamId);
  if (provider) params.set('provider', provider);
  const query = params.toString();
  return requestJson(`/api/v1/insights/overview${query ? `?${query}` : ''}`, { persona });
}

export function triggerProviderRefresh(persona, provider) {
  const params = new URLSearchParams({ provider });
  return requestJson(`/api/v1/ingestion/trigger?${params.toString()}`, {
    persona,
    method: 'POST',
  });
}
