import { useEffect, useState } from 'react';
import AnalyticsCharts from './components/AnalyticsCharts.jsx';
import KpiCards from './components/KpiCards.jsx';
import MetricsTable from './components/MetricsTable.jsx';
import ProviderStatusPanel from './components/ProviderStatusPanel.jsx';
import Sidebar from './components/Sidebar.jsx';
import {
  fetchCurrentUser,
  fetchOrganisations,
  fetchOverview,
  fetchTeams,
  triggerProviderRefresh,
} from './services/apiClient.js';

export default function App() {
  const [activeSection, setActiveSection] = useState('overview');
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  // Local Milestone 1 persona selector for testing backend RBAC enforcement
  const [persona, setPersona] = useState('admin');
  const [selectedOrg, setSelectedOrg] = useState('');
  const [selectedTeam, setSelectedTeam] = useState('');
  const [selectedProvider, setSelectedProvider] = useState('');

  const [currentUser, setCurrentUser] = useState(null);
  const [organisations, setOrganisations] = useState([]);
  const [teams, setTeams] = useState([]);
  const [overview, setOverview] = useState(null);

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [actionMessage, setActionMessage] = useState('');

  useEffect(() => {
    let cancelled = false;

    async function loadTenantContext() {
      setLoading(true);
      setErrorMessage('');
      setActionMessage('');
      try {
        const [me, orgList] = await Promise.all([
          fetchCurrentUser(persona),
          fetchOrganisations(persona),
        ]);
        if (cancelled) return;

        setCurrentUser(me);
        setOrganisations(orgList);

        const defaultOrg = me.role === 'admin' ? '' : me.organisation_id;
        const defaultTeam = me.role === 'member' && me.team_id ? me.team_id : '';
        setSelectedOrg(defaultOrg);
        setSelectedTeam(defaultTeam);
      } catch (err) {
        if (!cancelled) {
          setErrorMessage(
            `${err.message}. Ensure the FastAPI backend is running on http://127.0.0.1:8000.`
          );
          setLoading(false);
        }
      }
    }

    loadTenantContext();
    return () => {
      cancelled = true;
    };
  }, [persona]);

  useEffect(() => {
    let cancelled = false;

    async function loadTeamsAndOverview() {
      if (!currentUser) return;
      setLoading(true);
      setErrorMessage('');
      try {
        const [teamList, overviewData] = await Promise.all([
          fetchTeams(persona, selectedOrg || undefined),
          fetchOverview(persona, {
            organisationId: selectedOrg || undefined,
            teamId: selectedTeam || undefined,
            provider: selectedProvider || undefined,
          }),
        ]);
        if (cancelled) return;
        setTeams(teamList);
        setOverview(overviewData);
      } catch (err) {
        if (!cancelled) {
          setErrorMessage(err.message);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadTeamsAndOverview();
    return () => {
      cancelled = true;
    };
  }, [persona, currentUser, selectedOrg, selectedTeam, selectedProvider]);

  async function handleTriggerRefresh(providerSlug) {
    setActionMessage('');
    setErrorMessage('');
    try {
      const result = await triggerProviderRefresh(persona, providerSlug);
      setActionMessage(
        `Sync request accepted (${result.status}) for ${result.provider} as ${result.role} (${result.triggered_by}).`
      );
    } catch (err) {
      setErrorMessage(err.message);
    }
  }

  const canTriggerRefresh = currentUser?.role === 'admin' || currentUser?.role === 'manager';
  const lastRefreshFormatted = overview?.last_refresh_at
    ? new Date(overview.last_refresh_at).toLocaleString(undefined, {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
    : 'Not available';

  return (
    <>
      <a href="#main-content" className="skip-link visually-hidden">
        Skip to main content
      </a>

      <div className="app-shell">
        <Sidebar
          activeSection={activeSection}
          onSelectSection={setActiveSection}
          currentUser={currentUser}
          mobileOpen={mobileDrawerOpen}
          onCloseMobile={() => setMobileDrawerOpen(false)}
        />

        <div className="main-area">
          <header className="topbar">
            <div className="topbar-title-group">
              <button
                type="button"
                className="menu-trigger"
                aria-label="Open navigation menu"
                aria-controls="mobile-nav-drawer"
                aria-expanded={mobileDrawerOpen}
                onClick={() => setMobileDrawerOpen(true)}
              >
                Menu
              </button>
              <div>
                <h1>AI Engineering Insights Hub</h1>
                <p className="topbar-subtitle">
                  GitHub, Hugging Face &amp; Stack Exchange Analytics
                </p>
              </div>
            </div>

            <div className="meta-refresh-badge" aria-live="polite">
              Last Data Refresh: <strong>{lastRefreshFormatted}</strong>
            </div>
          </header>

          <main id="main-content" className="content-body" tabIndex={-1}>
            <div className="demo-banner" role="note">
              <span>
                <strong>Demonstration Notice:</strong>{' '}
                {overview?.data_notice ||
                  'Uses public developer ecosystem APIs and clearly labelled demo seed data — not internal Progress Software company data.'}
              </span>
              <span>
                Scope:{' '}
                <strong>
                  {currentUser ? `${currentUser.role.toUpperCase()} (${currentUser.email})` : '—'}
                </strong>
              </span>
            </div>

            {errorMessage && (
              <div role="alert" className="error-banner">
                <strong>API Notice:</strong> {errorMessage}
              </div>
            )}

            {actionMessage && (
              <div role="status" className="action-banner">
                {actionMessage}
              </div>
            )}

            <section aria-label="Dashboard Filters" className="filter-toolbar">
              <div className="filter-field">
                <label htmlFor="persona-select">Demo Role Preview (RBAC)</label>
                <select
                  id="persona-select"
                  value={persona}
                  onChange={(e) => setPersona(e.target.value)}
                >
                  <option value="admin">Admin (All Orgs &amp; Teams)</option>
                  <option value="manager">Manager (Applied ML Team)</option>
                  <option value="member">Member (Developer Platform)</option>
                </select>
              </div>

              <div className="filter-field">
                <label htmlFor="org-select">Organisation</label>
                <select
                  id="org-select"
                  value={selectedOrg}
                  disabled={currentUser?.role !== 'admin'}
                  onChange={(e) => {
                    setSelectedOrg(e.target.value);
                    setSelectedTeam('');
                  }}
                >
                  {currentUser?.role === 'admin' && (
                    <option value="">All Organisations</option>
                  )}
                  {organisations.map((org) => (
                    <option key={org.id} value={org.id}>
                      {org.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="filter-field">
                <label htmlFor="team-select">Team</label>
                <select
                  id="team-select"
                  value={selectedTeam}
                  disabled={currentUser?.role === 'member'}
                  onChange={(e) => setSelectedTeam(e.target.value)}
                >
                  {currentUser?.role !== 'member' && <option value="">All Allowed Teams</option>}
                  {teams.map((team) => (
                    <option key={team.id} value={team.id}>
                      {team.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="filter-field">
                <label htmlFor="provider-select">Data Provider</label>
                <select
                  id="provider-select"
                  value={selectedProvider}
                  onChange={(e) => setSelectedProvider(e.target.value)}
                >
                  <option value="">All Providers</option>
                  <option value="github">GitHub API</option>
                  <option value="huggingface">Hugging Face API</option>
                  <option value="stackexchange">Stack Exchange API</option>
                </select>
              </div>
            </section>

            {loading && !overview ? (
              <div className="card" role="status">
                Loading dashboard metrics...
              </div>
            ) : (
              <>
                <KpiCards kpis={overview?.kpis} />

                {(activeSection === 'overview' || activeSection === 'providers') && (
                  <div className="analytics-grid">
                    <AnalyticsCharts metrics={overview?.metrics} />
                    <ProviderStatusPanel
                      providers={overview?.providers}
                      canTriggerRefresh={canTriggerRefresh}
                      onTriggerRefresh={handleTriggerRefresh}
                    />
                  </div>
                )}

                {(activeSection === 'overview' || activeSection === 'explorer') && (
                  <MetricsTable metrics={overview?.metrics} />
                )}
              </>
            )}
          </main>
        </div>
      </div>
    </>
  );
}
