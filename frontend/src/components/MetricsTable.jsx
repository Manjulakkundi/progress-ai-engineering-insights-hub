export default function MetricsTable({ metrics }) {
  return (
    <section className="card" aria-labelledby="metrics-table-heading">
      <div className="section-header">
        <div>
          <h2 id="metrics-table-heading">Processed Analytics Explorer</h2>
          <p className="section-caption">
            Cleaned records queried from the processed analytics layer (separated from raw JSON)
          </p>
        </div>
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
              <th scope="col">Recorded</th>
            </tr>
          </thead>
          <tbody>
            {(metrics || []).length === 0 ? (
              <tr>
                <td colSpan={6}>No processed metrics available for the current selection.</td>
              </tr>
            ) : (
              metrics.map((row) => (
                <tr key={`${row.provider_slug}-${row.entity_key}`}>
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
