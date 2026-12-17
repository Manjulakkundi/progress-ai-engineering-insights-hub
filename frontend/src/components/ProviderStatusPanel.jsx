export default function ProviderStatusPanel({
  providers,
  canTriggerRefresh,
  onTriggerRefresh,
}) {
  return (
    <section className="card" aria-labelledby="providers-heading">
      <div className="section-header">
        <div>
          <h2 id="providers-heading">Provider Status</h2>
          <p className="section-caption">3 independent public API sources</p>
        </div>
      </div>

      <ul className="provider-list">
        {(providers || []).map((provider) => {
          const statusClass =
            provider.status === 'healthy'
              ? 'status-healthy'
              : provider.status === 'degraded'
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
                  Refreshed:{' '}
                  {new Date(provider.last_refresh_at).toLocaleString(undefined, {
                    dateStyle: 'short',
                    timeStyle: 'short',
                  })}
                </span>
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={!canTriggerRefresh}
                  title={
                    canTriggerRefresh
                      ? `Trigger ${provider.display_name} refresh`
                      : 'Restricted to Manager or Admin roles'
                  }
                  onClick={() => onTriggerRefresh(provider.slug)}
                >
                  {canTriggerRefresh ? 'Trigger Sync' : 'Manager+ Only'}
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
