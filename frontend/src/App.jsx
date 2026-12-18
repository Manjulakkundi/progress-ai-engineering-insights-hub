import { useCallback, useEffect, useState } from 'react';
import AnalyticsCharts from './components/AnalyticsCharts.jsx';
import IngestionRunsPanel from './components/IngestionRunsPanel.jsx';
import KpiCards from './components/KpiCards.jsx';
import LoginScreen from './components/LoginScreen.jsx';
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
  extractOAuthCallbackError,
  getInitialSession,
  isSupabaseAuthConfigured,
  signInWithGoogle,
  signOutSession,
  subscribeAuthStateChange,
} from './services/supabaseAuth.js';

export default function App() {
  const [activeSection, setActiveSection] = useState('overview');
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  const supabaseReady = isSupabaseAuthConfigured();
  const [authChecking, setAuthChecking] = useState(supabaseReady);
  const [session, setSession] = useState(null);
  const [signingIn, setSigningIn] = useState(false);
  const [authError, setAuthError] = useState(() => extractOAuthCallbackError() || '');

  // Local dev-only demo mode (never active in production builds or when Supabase session exists)
  const [devDemoEnabled, setDevDemoEnabled] = useState(false);
  const [persona, setPersona] = useState('member');

  const [selectedOrg, setSelectedOrg] = useState('');
  const [selectedTeam, setSelectedTeam] = useState('');
  const [ingestionTeamId, setIngestionTeamId] = useState('');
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

  const [loading, setLoading] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [actionMessage, setActionMessage] = useState('');
  const [reloadNonce, setReloadNonce] = useState(0);

  const isAuthenticated = Boolean(session?.access_token) || (import.meta.env.DEV && devDemoEnabled);

  useEffect(() => {
    if (!supabaseReady) {
      setAuthChecking(false);
      return undefined;
    }

    let active = true;

    async function initAuth() {
      try {
        const { session: initialSession, error } = await getInitialSession();
        if (!active) return;
        if (error) {
          setAuthError(error.message);
        }
        setSession(initialSession);
        if (initialSession) {
          setDevDemoEnabled(false);
        }
      } catch (err) {
        if (active) {
          setAuthError(err.message || 'Failed to initialize Supabase Auth session.');
        }
      } finally {
        if (active) {
          setAuthChecking(false);
        }
      }
    }

    initAuth();

    const unsubscribe = subscribeAuthStateChange((event, nextSession) => {
      if (!active) return;
      setSession(nextSession);
      if (nextSession) {
        setDevDemoEnabled(false);
        setAuthError('');
      }
      if (event === 'SIGNED_OUT') {
        setCurrentUser(null);
        setSummary(null);
        setRecordsPage(null);
      }
    });

    return () => {
      active = false;
      unsubscribe();
    };
  }, [supabaseReady]);

  const authCtx = {
    persona,
    useDemoPersona: import.meta.env.DEV && devDemoEnabled && !session?.access_token,
  };

  useEffect(() => {
    if (!isAuthenticated) {
      setCurrentUser(null);
      return undefined;
    }

    let cancelled = false;

    async function loadUserAndOrgs() {
      setLoading(true);
      setErrorMessage('');
      try {
        const [me, orgList] = await Promise.all([
          fetchCurrentUser(authCtx),
          fetchOrganisations(authCtx),
        ]);
        if (cancelled) return;
        setCurrentUser(me);
        setOrganisations(orgList);
        setSelectedOrg(me.role === 'admin' ? '' : me.organisation_id);
        setSelectedTeam(me.role === 'member' && me.team_id ? me.team_id : '');
        setPage(1);
      } catch (err) {
        if (cancelled) return;
        if (err.status === 401) {
          if (session) {
            await signOutSession().catch(() => {});
            setSession(null);
          }
          setDevDemoEnabled(false);
          setAuthError(`${err.message} Please sign in again.`);
        } else if (err.status === 403) {
          setErrorMessage(
            `Access denied (403): ${err.message}. Contact an administrator if your profile or role needs provisioning.`
          );
        } else {
          setErrorMessage(err.message);
        }
        setLoading(false);
      }
    }

    loadUserAndOrgs();
    return () => {
      cancelled = true;
    };
  }, [isAuthenticated, session?.access_token, devDemoEnabled, persona]);

  const loadDashboardData = useCallback(async () => {
    if (!currentUser || !isAuthenticated) return;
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
        fetchTeams(authCtx, selectedOrg || undefined),
        fetchDashboardSummary(authCtx, filters),
        fetchProviderStats(authCtx, filters),
        fetchDashboardTrends(authCtx, filters),
        fetchProviderStatuses(authCtx),
        fetchRecordsPaginated(authCtx, filters),
        canSeeRuns ? fetchIngestionRuns(authCtx, filters) : Promise.resolve([]),
      ]);

      setTeams(teamList);
      setSummary(summaryData);
      setProviderStats(statsData);
      setTrends(trendsData);
      setProviders(providerList);
      setRecordsPage(recordsData);
      setIngestionRuns(runsData);

      if (selectedTeam) {
        setIngestionTeamId(selectedTeam);
      } else if (teamList.length > 0 && !teamList.some((t) => t.id === ingestionTeamId)) {
        setIngestionTeamId(teamList[0].id);
      }
    } catch (err) {
      if (err.status === 401) {
        if (session) {
          await signOutSession().catch(() => {});
          setSession(null);
        }
        setDevDemoEnabled(false);
        setAuthError(`${err.message} Please sign in again.`);
      } else if (err.status === 403) {
        setErrorMessage(`Access denied (403): ${err.message}`);
      } else {
        setErrorMessage(err.message);
      }
    } finally {
      setLoading(false);
    }
  }, [
    currentUser,
    isAuthenticated,
    session?.access_token,
    devDemoEnabled,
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

  async function handleGoogleSignIn() {
    setSigningIn(true);
    setAuthError('');
    try {
      await signInWithGoogle();
    } catch (err) {
      setAuthError(err.message || 'Unable to start Google Sign-In.');
      setSigningIn(false);
    }
  }

  async function handleSignOut() {
    setActionMessage('');
    setErrorMessage('');
    try {
      if (session) {
        await signOutSession();
      }
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setSession(null);
      setDevDemoEnabled(false);
      setCurrentUser(null);
      setSummary(null);
      setRecordsPage(null);
    }
  }

  async function handleTriggerIngestion(providerSlug) {
    setIngesting(true);
    setActionMessage('');
    setErrorMessage('');
    try {
      const run = await triggerIngestion(authCtx, {
        provider: providerSlug,
        organisationId: selectedOrg || currentUser?.organisation_id,
        teamId: ingestionTeamId || null,
      });
      setActionMessage(
        `Ingestion run ${run.status}: collected ${run.records_collected} raw records and saved ${run.records_processed} processed records.`
      );
      setReloadNonce((n) => n + 1);
    } catch (err) {
      if (err.status === 403) {
        setErrorMessage(`Access denied (403): ${err.message}`);
      } else {
        setErrorMessage(err.message);
      }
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

  if (authChecking) {
    return (
      <main id="main-content" className="login-shell" tabIndex={-1}>
        <div className="card" role="status">
          Checking authentication session...
        </div>
      </main>
    );
  }

  if (!isAuthenticated) {
    return (
      <LoginScreen
        supabaseReady={supabaseReady}
        signingIn={signingIn}
        authError={authError}
        onGoogleSignIn={handleGoogleSignIn}
        onEnterDevDemo={() => {
          setAuthError('');
          setPersona('member');
          setDevDemoEnabled(true);
        }}
      />
    );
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
              <button type="button" className="btn-secondary" onClick={handleSignOut}>
                {session ? 'Sign Out' : 'Exit Dev Demo'}
              </button>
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
                    ? `${currentUser.role.toUpperCase()} (${currentUser.email})`
                    : session?.user?.email || 'Authenticating...'}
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

            {currentUser && (
              <search>
                <form
                  aria-label="Dashboard filters"
                  className="filter-toolbar"
                  onSubmit={handleFilterSubmit}
                >
                  {import.meta.env.DEV && devDemoEnabled && !session?.access_token && (
                    <div className="filter-field">
                      <label htmlFor="persona-select">Dev Role Preview</label>
                      <select
                        id="persona-select"
                        name="persona"
                        value={persona}
                        onChange={(e) => setPersona(e.target.value)}
                      >
                        <option value="member">Member (Dev Platform)</option>
                        <option value="manager">Manager (Applied ML Team)</option>
                        <option value="admin">Admin (All Orgs &amp; Trigger)</option>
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
            )}

            {loading && !summary && !errorMessage ? (
              <div className="card" role="status">
                Loading analytics from backend API...
              </div>
            ) : currentUser ? (
              <>
                <KpiCards summary={summary} />

                {(activeSection === 'overview' || activeSection === 'providers') && (
                  <div className="analytics-grid">
                    <AnalyticsCharts providerStats={providerStats} trends={trends} />
                    <ProviderStatusPanel
                      providers={providers}
                      isAdmin={isAdmin}
                      ingesting={ingesting}
                      teams={teams}
                      targetTeamId={ingestionTeamId}
                      onTargetTeamChange={setIngestionTeamId}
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
            ) : null}
          </main>
        </div>
      </div>
    </>
  );
}
