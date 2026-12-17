export default function KpiCards({ summary }) {
  const cards = [
    {
      label: 'Repositories Collected',
      value: summary?.repositories_collected ?? 0,
      helper: 'Unique GitHub public repositories',
    },
    {
      label: 'AI Models Collected',
      value: summary?.models_collected ?? 0,
      helper: 'Unique Hugging Face public models',
    },
    {
      label: 'Developer Questions',
      value: summary?.questions_collected ?? 0,
      helper: 'Stack Exchange AI & backend threads/tags',
    },
    {
      label: 'Total Processed Records',
      value: summary?.total_processed_records ?? 0,
      helper: `From ${summary?.total_raw_records ?? 0} raw payloads (${summary?.active_providers ?? 0}/3 providers healthy)`,
    },
  ];

  return (
    <section aria-label="Key Performance Indicators" className="kpi-grid">
      {cards.map((card) => (
        <article key={card.label} className="card">
          <p className="kpi-label">{card.label}</p>
          <p className="kpi-value">{Number(card.value).toLocaleString()}</p>
          <p className="kpi-helper">{card.helper}</p>
        </article>
      ))}
    </section>
  );
}
