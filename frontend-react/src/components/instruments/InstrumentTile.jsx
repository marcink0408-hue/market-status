import StatusIndicator from '../layout/StatusIndicator.jsx';
import { formatSymbolName } from '../../config.js';
import { formatWatchText, trendPl } from '../../utils/format.js';

function evidencePill(status) {
  if (status === 'KANDYDAT') {
    return (
      <span className="evidence-pill evidence-kandydat" title="Strategia z potwierdzoną przewagą w holdout">
        KANDYDAT
      </span>
    );
  }
  if (status === 'OBSERWACJA') {
    return (
      <span className="evidence-pill evidence-obserwacja" title="tylko obserwacja, brak potwierdzonej przewagi">
        OBSERWACJA
      </span>
    );
  }
  return null;
}

export default function InstrumentTile({ instrument, selected, onSelect }) {
  const name = formatSymbolName(instrument.symbol);
  const signal = instrument.signal || {};
  const evidence = signal.evidence_status;
  const isReady = instrument.status === 'READY';
  const isWatch = instrument.status === 'WATCH';

  const strategies = instrument.strategies || [];
  const bestId = instrument.najlepsza;
  const best = strategies.find((s) => s.id === bestId) || strategies[0] || null;
  const bestStrategyName = best ? best.nazwa : (evidence ? evidence : '—');
  const bestStrategyStatus = best ? best.status : null;
  const bestStrategyPct = best ? (best.zgodnosc_pct ?? 0) : 0;
  const bestStrategyMissing = best ? best.brakuje : null;

  return (
    <button
      type="button"
      data-instrument={instrument.symbol}
      aria-pressed={selected}
      className={`list-item ${selected ? 'selected' : ''}`}
      onClick={() => onSelect?.(instrument)}
    >
      <span className="icon" aria-hidden="true">📊</span>
      <span className="font-head font-semibold text-sm text-primary">{name}</span>
      <div className="flex-1"></div>
      <StatusIndicator status={instrument.status} />
      <span className="text-xs text-muted">{trendPl(instrument.regime)}</span>
    </button>
  );
}
