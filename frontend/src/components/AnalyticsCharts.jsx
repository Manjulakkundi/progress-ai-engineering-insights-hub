import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export default function AnalyticsCharts({ metrics }) {
  const chartData = (metrics || []).map((item) => ({
    name: item.entity_name,
    value: item.metric_value,
    provider: item.provider_slug,
    unit: item.unit,
  }));

  return (
    <section className="card" aria-labelledby="chart-heading">
      <div className="section-header">
        <div>
          <h2 id="chart-heading">Cross-Provider Activity Comparison</h2>
          <p className="section-caption">
            Normalized metric magnitudes across tracked public entities (demo seed values)
          </p>
        </div>
      </div>

      {chartData.length === 0 ? (
        <p className="section-caption">No metrics match the selected filters.</p>
      ) : (
        <div className="chart-box" role="img" aria-label="Bar chart comparing processed metrics by entity">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 8, right: 16, left: 12, bottom: 24 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
              <YAxis
                scale="log"
                domain={[100, 'auto']}
                allowDataOverflow
                tickFormatter={(v) => Intl.NumberFormat('en', { notation: 'compact' }).format(v)}
                tick={{ fontSize: 12, fill: '#475569' }}
              />
              <Tooltip
                formatter={(value, _name, entry) => [
                  `${Number(value).toLocaleString()} ${entry?.payload?.unit || ''}`,
                  entry?.payload?.provider || 'Metric',
                ]}
              />
              <Bar dataKey="value" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
