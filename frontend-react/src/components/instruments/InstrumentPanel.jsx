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
    <section className="space-y-lg flex-col gap-lg" aria-labelledby="instruments-heading">
      <div className="flex items-center gap-sm mb-md">
        <span className="border-color w-full h-[1px] flex-shrink-0" aria-hidden="true" />
        <h2 id="instruments-heading" className="font-head font-semibold text-lg text-primary">INSTRUMENTY</h2>
        <span className="border-color w-full h-[1px] flex-shrink-0" aria-hidden="true" />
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
