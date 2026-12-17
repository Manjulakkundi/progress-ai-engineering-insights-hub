export default function IngestionRunsPanel({ runs, role }) {
  const canViewRuns = role === 'admin' || role === 'manager';

  return (
    <section className="card" aria-labelledby="ingestion-runs-heading">
      <div className="section-header">
        <div>
          <h2 id="ingestion-runs-heading">Recent Ingestion Activity</h2>
          <p className="section-caption">
            Audit trail of raw collection and normalization runs (Admin &amp; Manager visibility)
          </p>
        </div>
      </div>

      {!canViewRuns ? (
        <p className="empty-state">
          Ingestion run audit logs are restricted to Manager and Admin roles.
        </p>
      ) : (runs || []).length === 0 ? (
        <p className="empty-state">No ingestion runs recorded yet.</p>
      ) : (
        <div
          tabIndex={0}
          role="region"
          aria-labelledby="ingestion-runs-heading"
          className="table-wrapper"
        >
          <table className="metrics-table runs-table">
            <caption className="visually-hidden">Recent ingestion run statuses</caption>
            <thead>
              <tr>
                <th scope="col">Started</th>
                <th scope="col">Scope</th>
                <th scope="col">Trigger</th>
                <th scope="col">Status</th>
                <th scope="col">Collected / Processed</th>
                <th scope="col">Notes</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <tr key={run.id}>
                  <th scope="row">
                    {new Date(run.started_at).toLocaleString(undefined, {
                      dateStyle: 'short',
                      timeStyle: 'short',
                    })}
                  </th>
                  <td>{run.provider_slug || 'All Providers'}</td>
                  <td>{run.trigger_type}</td>
                  <td>
                    <span
                      className={`status-pill ${
                        run.status === 'completed'
                          ? 'status-healthy'
                          : run.status === 'partial' || run.status === 'running'
                          ? 'status-degraded'
                          : 'status-error'
                      }`}
                    >
                      {run.status}
                    </span>
                  </td>
                  <td className="numeric-cell">
                    {run.records_collected} / {run.records_processed}
                  </td>
                  <td>{run.error_message || 'OK'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
