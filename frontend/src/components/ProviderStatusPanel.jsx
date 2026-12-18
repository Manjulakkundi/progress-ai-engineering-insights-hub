export default function ProviderStatusPanel({
  providers,
  isAdmin,
  ingesting,
  teams,
  targetTeamId,
  onTargetTeamChange,
  onTriggerIngestion,
}) {
  const selectedTeamObj = (teams || []).find((t) => t.id === targetTeamId);
  const targetLabel = selectedTeamObj
    ? selectedTeamObj.name
    : 'Organisation-Wide (shared across all teams)';

  return (
    <section className="card" aria-labelledby="providers-heading">
      <div className="section-header">
        <div>
          <h2 id="providers-heading">Provider Health &amp; Sync</h2>
          <p className="section-caption">3 independent public API sources</p>
        </div>
        <button
          type="button"
          className="btn-primary"
          disabled={!isAdmin || ingesting}
          title={
            isAdmin
              ? `Run ingestion across all 3 providers for ${targetLabel}`
              : 'Restricted to Admin users'
          }
          onClick={() => onTriggerIngestion(null)}
        >
          {ingesting ? 'Ingesting...' : isAdmin ? 'Run All Providers' : 'Admin Only'}
        </button>
      </div>

      {isAdmin && (
        <div className="ingestion-target-box">
          <label htmlFor="ingestion-team-select">Ingestion Target Team</label>
          <select
            id="ingestion-team-select"
            value={targetTeamId}
            disabled={ingesting}
            onChange={(e) => onTargetTeamChange(e.target.value)}
          >
            {(teams || []).map((team) => (
              <option key={team.id} value={team.id}>
                {team.name} (team-scoped)
              </option>
            ))}
            <option value="">Organisation-Wide (shared, team_id = NULL)</option>
          </select>
          <p className="section-caption">
            New records will be tagged to: <strong>{targetLabel}</strong>
          </p>
        </div>
      )}

      <ul className="provider-list">
        {(providers || []).map((provider) => {
          const statusClass =
            provider.status === 'healthy'
              ? 'status-healthy'
              : provider.status === 'degraded' || provider.status === 'pending'
              ? 'status-degraded'
              : 'status-error';

          return (
            <li key={provider.slug} className="provider-item">
              <div className="provider-item-top">
                <span className="provider-name">{provider.display_name}</span>
                <span className={`status-pill ${statusClass}`}>{provider.status}</span>
              </div>
              <p className="section-caption">{provider.description}</p>
              <div className="provider-meta">
                <span>
                  {provider.last_refresh_at
                    ? `Refreshed: ${new Date(provider.last_refresh_at).toLocaleString(undefined, {
                        dateStyle: 'short',
                        timeStyle: 'short',
                      })}`
                    : 'Not yet refreshed'}
                </span>
                <span>{provider.records_tracked ?? 0} tracked</span>
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={!isAdmin || ingesting}
                  title={
                    isAdmin
                      ? `Ingest ${provider.display_name} for ${targetLabel}`
                      : 'Ingestion trigger is restricted to Admin role'
                  }
                  onClick={() => onTriggerIngestion(provider.slug)}
                >
                  {isAdmin ? 'Sync Now' : 'Admin Only'}
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
