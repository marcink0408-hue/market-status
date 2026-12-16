import InstrumentCard from './InstrumentCard.jsx';

export default function InstrumentGrid({ instruments, timeframe, INSTRUMENT_GROUPS, GROUP_LABELS, onSelect }) {
  return (
    <section className="rp-grid">
      {Object.entries(INSTRUMENT_GROUPS).map(([groupKey, symbols]) => {
        const groupInstruments = instruments.filter(inst => symbols.includes(inst.symbol));
        if (groupInstruments.length === 0) return null;
        return (
          <div key={groupKey} className="rp-group">
            <h3 className="rp-group-title">{GROUP_LABELS[groupKey]}</h3>
            <div className="rp-card-row">
              {groupInstruments.map(inst => (
                <InstrumentCard
                  key={inst.symbol}
                  instrument={inst}
                  timeframe={timeframe}
                  onSelect={onSelect}
                />
              ))}
            </div>
          </div>
        );
      })}
    </section>
  );
}