import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

function pivotTrendsByDate(trends) {
  const byDate = {};
  for (const row of trends || []) {
    if (!byDate[row.bucket_date]) {
      byDate[row.bucket_date] = {
        date: row.bucket_date,
        github: 0,
        huggingface: 0,
        stackexchange: 0,
      };
    }
    byDate[row.bucket_date][row.provider_slug] = row.record_count;
  }
  return Object.values(byDate);
}

export default function AnalyticsCharts({ providerStats, trends }) {
  const distributionData = (providerStats || []).map((item) => ({
    name: item.provider_name.replace(' API', ''),
    records: item.processed_count,
    status: item.status,
  }));

  const trendData = pivotTrendsByDate(trends);

  return (
    <div className="charts-column">
      <section className="card" aria-labelledby="distribution-chart-heading">
        <div className="section-header">
          <div>
            <h2 id="distribution-chart-heading">Provider-Wise Record Distribution</h2>
            <p className="section-caption">
              Processed analytics records aggregated from the database per provider
            </p>
          </div>
        </div>

        {distributionData.every((d) => d.records === 0) ? (
          <p className="empty-state">No provider records match the current filters.</p>
        ) : (
          <div className="chart-box" role="img" aria-label="Bar chart of processed records per provider">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={distributionData} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                <Tooltip />
                <Bar dataKey="records" name="Processed Records" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>

      <section className="card" aria-labelledby="trends-chart-heading">
        <div className="section-header">
          <div>
            <h2 id="trends-chart-heading">Historical Activity Trends (UTC Date)</h2>
            <p className="section-caption">
              Daily record volume across GitHub, Hugging Face, and Stack Exchange
            </p>
          </div>
        </div>

        {trendData.length === 0 ? (
          <p className="empty-state">No historical activity data for the selected date range.</p>
        ) : (
          <div className="chart-box" role="img" aria-label="Line chart of daily records per provider">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendData} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: '#475569' }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="github" name="GitHub" stroke="#1d4ed8" strokeWidth={2} />
                <Line type="monotone" dataKey="huggingface" name="Hugging Face" stroke="#0f766e" strokeWidth={2} />
                <Line type="monotone" dataKey="stackexchange" name="Stack Exchange" stroke="#b45309" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>
    </div>
  );
}
