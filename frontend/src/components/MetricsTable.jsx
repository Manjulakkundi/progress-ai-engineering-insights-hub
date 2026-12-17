export default function MetricsTable({
  recordsPage,
  onPageChange,
}) {
  const items = recordsPage?.items || [];
  const page = recordsPage?.page || 1;
  const totalPages = recordsPage?.total_pages || 1;
  const total = recordsPage?.total ?? items.length;

  return (
    <section className="card" aria-labelledby="metrics-table-heading">
      <div className="section-header">
        <div>
          <h2 id="metrics-table-heading">Processed Analytics Explorer</h2>
          <p className="section-caption">
            Showing {items.length} of {total} normalized records from `processed_data`
          </p>
        </div>

        <nav aria-label="Records pagination" className="pagination-controls">
          <button
            type="button"
            className="btn-secondary"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
          >
            Previous
          </button>
          <span className="pagination-label">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            className="btn-secondary"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
          >
            Next
          </button>
        </nav>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="metrics-table-heading"
        className="table-wrapper"
      >
        <table className="metrics-table">
          <caption className="visually-hidden">
            Normalized metrics from GitHub, Hugging Face, and Stack Exchange
          </caption>
          <thead>
            <tr>
              <th scope="col">Entity</th>
              <th scope="col">Provider</th>
              <th scope="col">Category</th>
              <th scope="col">Metric</th>
              <th scope="col">Value</th>
              <th scope="col">Recorded (UTC)</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={6}>No processed records match the selected filters.</td>
              </tr>
            ) : (
              items.map((row) => (
                <tr key={`${row.provider_slug}-${row.entity_key}-${row.recorded_at}`}>
                  <th scope="row">{row.entity_name}</th>
                  <td>{row.provider_slug}</td>
                  <td>{row.metric_category}</td>
                  <td>{row.metric_name}</td>
                  <td className="numeric-cell">
                    {Number(row.metric_value).toLocaleString()} {row.unit}
                  </td>
                  <td>
                    {new Date(row.recorded_at).toLocaleString(undefined, {
                      dateStyle: 'short',
                      timeStyle: 'short',
                    })}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
