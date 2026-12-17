import { useCallback, useEffect, useState } from 'react';
import AnalyticsCharts from './components/AnalyticsCharts.jsx';
import IngestionRunsPanel from './components/IngestionRunsPanel.jsx';
import KpiCards from './components/KpiCards.jsx';
import MetricsTable from './components/MetricsTable.jsx';
import ProviderStatusPanel from './components/ProviderStatusPanel.jsx';
import Sidebar from './components/Sidebar.jsx';
import {
  fetchCurrentUser,
  fetchDashboardSummary,
  fetchDashboardTrends,
  fetchIngestionRuns,
  fetchOrganisations,
  fetchProviderStats,
  fetchProviderStatuses,
  fetchRecordsPaginated,
  fetchTeams,
  triggerIngestion,
} from './services/apiClient.js';
import {
  consumeOAuthRedirectToken,
  isSupabaseAuthConfigured,
  signOutSession,
  startGoogleSignIn,
} from './services/supabaseAuth.js';

export default function App() {
  const [activeSection, setActiveSection] = useState('overview');
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  const [accessToken, setAccessToken] = useState(() => consumeOAuthRedirectToken());
  const [persona, setPersona] = useState('admin');

  const [selectedOrg, setSelectedOrg] = useState('');
  const [selectedTeam, setSelectedTeam] = useState('');
  const [selectedProvider, setSelectedProvider] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [page, setPage] = useState(1);

  const [currentUser, setCurrentUser] = useState(null);
  const [organisations, setOrganisations] = useState([]);
  const [teams, setTeams] = useState([]);
  const [summary, setSummary] = useState(null);
  const [providerStats, setProviderStats] = useState([]);
  const [trends, setTrends] = useState([]);
  const [providers, setProviders] = useState([]);
  const [ingestionRuns, setIngestionRuns] = useState([]);
  const [recordsPage, setRecordsPage] = useState(null);

  const [loading, setLoading] = useState(true);
  const [ingesting, setIngesting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [actionMessage, setActionMessage] = useState('');
  const [reloadNonce, setReloadNonce] = useState(0);

  const supabaseReady = isSupabaseAuthConfigured();

  useEffect(() => {
    let cancelled = false;

    async function loadUserAndOrgs() {
      setLoading(true);
      setErrorMessage('');
      try {
        const [me, orgList] = await Promise.all([
          fetchCurrentUser(persona),
          fetchOrganisations(persona),
        ]);
        if (cancelled) return;
        setCurrentUser(me);
        setOrganisations(orgList);
        setSelectedOrg(me.role === 'admin' ? '' : me.organisation_id);
        setSelectedTeam(me.role === 'member' && me.team_id ? me.team_id : '');
        setPage(1);
      } catch (err) {
        if (!cancelled) {
          setErrorMessage(
            `${err.message}. Verify FastAPI is running and authentication/database env vars are configured.`
          );
          setLoading(false);
        }
      }
    }

    loadUserAndOrgs();
    return () => {
      cancelled = true;
    };
  }, [persona, accessToken]);

  const loadDashboardData = useCallback(async () => {
    if (!currentUser) return;
    setLoading(true);
    setErrorMessage('');
    const filters = {
      organisationId: selectedOrg || undefined,
      teamId: selectedTeam || undefined,
      provider: selectedProvider || undefined,
      dateFrom: dateFrom || undefined,
      dateTo: dateTo || undefined,
      search: appliedSearch || undefined,
      page,
      pageSize: 10,
    };

    try {
      const canSeeRuns = currentUser.role === 'admin' || currentUser.role === 'manager';
      const [
        teamList,
        summaryData,
        statsData,
        trendsData,
        providerList,
        recordsData,
        runsData,
      ] = await Promise.all([
        fetchTeams(persona, selectedOrg || undefined),
        fetchDashboardSummary(persona, filters),
        fetchProviderStats(persona, filters),
        fetchDashboardTrends(persona, filters),
        fetchProviderStatuses(persona),
        fetchRecordsPaginated(persona, filters),
        canSeeRuns ? fetchIngestionRuns(persona, filters) : Promise.resolve([]),
      ]);

      setTeams(teamList);
      setSummary(summaryData);
      setProviderStats(statsData);
      setTrends(trendsData);
      setProviders(providerList);
      setRecordsPage(recordsData);
      setIngestionRuns(runsData);
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setLoading(false);
    }
  }, [
    currentUser,
    persona,
    selectedOrg,
    selectedTeam,
    selectedProvider,
    dateFrom,
    dateTo,
    appliedSearch,
    page,
    reloadNonce,
  ]);

  useEffect(() => {
    loadDashboardData();
  }, [loadDashboardData]);

  async function handleTriggerIngestion(providerSlug) {
    setIngesting(true);
    setActionMessage('');
    setErrorMessage('');
    try {
      const run = await triggerIngestion(persona, {
        provider: providerSlug,
        organisationId: selectedOrg || currentUser?.organisation_id,
        teamId: selectedTeam || null,
      });
      setActionMessage(
        `Ingestion run ${run.status}: collected ${run.records_collected} raw records and saved ${run.records_processed} processed records.`
      );
      setReloadNonce((n) => n + 1);
    } catch (err) {
      setErrorMessage(err.message);
    } finally {
      setIngesting(false);
    }
  }

  function handleFilterSubmit(event) {
    event.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  }

  function handleResetFilters() {
    setSelectedProvider('');
    setDateFrom('');
    setDateTo('');
    setSearchInput('');
    setAppliedSearch('');
    setPage(1);
  }

  const isAdmin = currentUser?.role === 'admin';
  const lastRefreshFormatted = summary?.last_refresh_at
    ? new Date(summary.last_refresh_at).toLocaleString(undefined, {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
    : 'Not yet ingested';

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

            <div className="topbar-actions">
              <div className="meta-refresh-badge" aria-live="polite">
                Last Data Refresh: <strong>{lastRefreshFormatted}</strong>
              </div>
              {supabaseReady ? (
                accessToken ? (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => {
                      signOutSession();
                      setAccessToken(null);
                    }}
                  >
                    Sign Out
                  </button>
                ) : (
                  <button type="button" className="btn-primary" onClick={startGoogleSignIn}>
                    Sign in with Google
                  </button>
                )
              ) : (
                <span className="meta-refresh-badge">Google Auth: Config Pending</span>
              )}
            </div>
          </header>

          <main id="main-content" className="content-body" tabIndex={-1}>
            <div className="demo-banner" role="note">
              <span>
                <strong>Data Source Notice:</strong>{' '}
                {summary?.data_notice ||
                  'Analytics reflect public GitHub, Hugging Face, and Stack Exchange data via backend APIs.'}
              </span>
              <span>
                Active Identity:{' '}
                <strong>
                  {currentUser
                    ? `${currentUser.role.toUpperCase()} (${currentUser.email}) [${currentUser.auth_source}]`
                    : '—'}
                </strong>
              </span>
            </div>

            {errorMessage && (
              <div role="alert" className="error-banner">
                <span>
                  <strong>Request Error:</strong> {errorMessage}
                </span>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => setReloadNonce((n) => n + 1)}
                >
                  Retry
                </button>
              </div>
            )}

            {actionMessage && (
              <div role="status" className="action-banner">
                {actionMessage}
              </div>
            )}

            <search>
              <form
                aria-label="Dashboard filters"
                className="filter-toolbar"
                onSubmit={handleFilterSubmit}
              >
                {import.meta.env.DEV && !accessToken && (
                  <div className="filter-field">
                    <label htmlFor="persona-select">Dev Role Preview</label>
                    <select
                      id="persona-select"
                      name="persona"
                      value={persona}
                      onChange={(e) => setPersona(e.target.value)}
                    >
                      <option value="admin">Admin (All Orgs &amp; Trigger)</option>
                      <option value="manager">Manager (Applied ML Team)</option>
                      <option value="member">Member (Dev Platform)</option>
                    </select>
                  </div>
                )}

                <div className="filter-field">
                  <label htmlFor="org-select">Organisation</label>
                  <select
                    id="org-select"
                    name="organisation_id"
                    value={selectedOrg}
                    disabled={!isAdmin}
                    onChange={(e) => {
                      setSelectedOrg(e.target.value);
                      setSelectedTeam('');
                      setPage(1);
                    }}
                  >
                    {isAdmin && <option value="">All Organisations</option>}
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
                    name="team_id"
                    value={selectedTeam}
                    disabled={currentUser?.role === 'member'}
                    onChange={(e) => {
                      setSelectedTeam(e.target.value);
                      setPage(1);
                    }}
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
                    name="provider"
                    value={selectedProvider}
                    onChange={(e) => {
                      setSelectedProvider(e.target.value);
                      setPage(1);
                    }}
                  >
                    <option value="">All Providers</option>
                    <option value="github">GitHub API</option>
                    <option value="huggingface">Hugging Face API</option>
                    <option value="stackexchange">Stack Exchange API</option>
                  </select>
                </div>

                <div className="filter-field">
                  <label htmlFor="date-from">From Date</label>
                  <input
                    id="date-from"
                    name="date_from"
                    type="date"
                    value={dateFrom}
                    onChange={(e) => {
                      setDateFrom(e.target.value);
                      setPage(1);
                    }}
                  />
                </div>

                <div className="filter-field">
                  <label htmlFor="date-to">To Date</label>
                  <input
                    id="date-to"
                    name="date_to"
                    type="date"
                    value={dateTo}
                    onChange={(e) => {
                      setDateTo(e.target.value);
                      setPage(1);
                    }}
                  />
                </div>

                <div className="filter-field">
                  <label htmlFor="search-input">Search Entity / Metric</label>
                  <input
                    id="search-input"
                    name="search"
                    type="search"
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    placeholder="e.g. fastapi, bge, langchain"
                    value={searchInput}
                    onChange={(e) => setSearchInput(e.target.value)}
                  />
                </div>

                <div className="filter-actions">
                  <button type="submit" className="btn-primary">
                    Apply
                  </button>
                  <button type="button" className="btn-secondary" onClick={handleResetFilters}>
                    Reset
                  </button>
                </div>
              </form>
            </search>

            {loading && !summary ? (
              <div className="card" role="status">
                Loading analytics from backend API...
              </div>
            ) : (
              <>
                <KpiCards summary={summary} />

                {(activeSection === 'overview' || activeSection === 'providers') && (
                  <div className="analytics-grid">
                    <AnalyticsCharts providerStats={providerStats} trends={trends} />
                    <ProviderStatusPanel
                      providers={providers}
                      isAdmin={isAdmin}
                      ingesting={ingesting}
                      onTriggerIngestion={handleTriggerIngestion}
                    />
                  </div>
                )}

                {(activeSection === 'overview' || activeSection === 'providers') && (
                  <IngestionRunsPanel runs={ingestionRuns} role={currentUser?.role} />
                )}

                {(activeSection === 'overview' || activeSection === 'explorer') && (
                  <MetricsTable recordsPage={recordsPage} onPageChange={setPage} />
                )}
              </>
            )}
          </main>
        </div>
      </div>
    </>
  );
}
