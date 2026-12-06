import InstrumentTile from './InstrumentTile.jsx';

export default function InstrumentPanel({
  instruments,
  activeSymbol,
  onSelect,
  submitted = {},
}) {
  const sorted = [...instruments].sort((a, b) => {
    const rank = (item) => (item.status === 'READY' ? 0 : item.status === 'WATCH' ? 1 : 2);
    return rank(a) - rank(b) || String(a.symbol).localeCompare(String(b.symbol));
  });

  const isSubmitted = (instrument) => {
    if (!instrument.signal) return false;
    return submitted[`${instrument.symbol}+${instrument.signal.signal_bar_date}`] === true;
  };

  return (
    <section className="space-y-4" aria-labelledby="instruments-heading">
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
            submitted={isSubmitted(instrument)}
          />
        ))}
      </div>
    </section>
  );
}
