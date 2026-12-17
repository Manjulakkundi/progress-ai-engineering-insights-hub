export default function KpiCards({ kpis }) {
  const cards = [
    {
      label: 'Repositories Tracked',
      value: kpis?.repositories_tracked ?? 0,
      helper: 'GitHub public engineering signals',
    },
    {
      label: 'AI Models Indexed',
      value: kpis?.models_indexed ?? 0,
      helper: 'Hugging Face Hub public models',
    },
    {
      label: 'Community Threads',
      value: kpis?.community_threads ?? 0,
      helper: 'Stack Exchange AI & backend tags',
    },
    {
      label: 'Active Providers',
      value: kpis?.active_providers ?? 0,
      helper: 'Healthy independent data sources',
    },
  ];

  return (
    <section aria-label="Key Performance Indicators" className="kpi-grid">
      {cards.map((card) => (
        <article key={card.label} className="card">
          <p className="kpi-label">{card.label}</p>
          <p className="kpi-value">{card.value.toLocaleString()}</p>
          <p className="kpi-helper">{card.helper}</p>
        </article>
      ))}
    </section>
  );
}
