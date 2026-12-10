import InstrumentTile from './InstrumentTile.jsx';

export default function InstrumentPanel({
  instruments,
  activeSymbol,
  onSelect,
}) {
  const sorted = [...instruments].sort((a, b) => {
    const rank = (item) => (item.status === 'READY' ? 0 : item.status === 'WATCH' ? 1 : 2);
    return rank(a) - rank(b) || String(a.symbol).localeCompare(String(b.symbol));
  });

  return (
    <section className="space-y-md" aria-labelledby="instruments-heading">
      <div className="section-heading">
        <span className="heading-line" aria-hidden="true" />
        <h2 id="instruments-heading">INSTRUMENTY</h2>
        <span className="heading-line" aria-hidden="true" />
      </div>
      <div className="instrument-grid" id="instrument-tiles">
        {sorted.map((instrument) => (
          <InstrumentTile
            key={instrument.symbol}
            instrument={instrument}
            selected={String(activeSymbol).toLowerCase() === String(instrument.symbol).toLowerCase()}
            onSelect={onSelect}
          />
        ))}
      </div>
    </section>
  );
}
