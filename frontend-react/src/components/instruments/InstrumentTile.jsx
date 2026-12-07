import StatusIndicator from '../layout/StatusIndicator.jsx';
import { formatSymbolName, GROUP_LABELS } from '../../config.js';
import { formatPct } from '../../utils/format.js';

function setupLabel(instrument) {
  if (!instrument.signal) return null;
  const dir = instrument.signal.direction === 'LONG' ? 'Kupno' : 'Sprzedaż';
  return `${instrument.signal.type} · ${dir}`;
}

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

export default function InstrumentTile({ instrument, selected, onSelect, submitted }) {
  const name = formatSymbolName(instrument.symbol);
  const setup = setupLabel(instrument);
  const isReady = instrument.status === 'READY';
  const isWatch = instrument.status === 'WATCH';
  const signal = instrument.signal || {};
  const strategyName = signal.strategy || 'BRAK STRATEGII';
  const evidence = signal.evidence_status;

  return (
    <button
      type="button"
      data-instrument={instrument.symbol}
      aria-pressed={selected}
      className={`instrument-tile ${selected ? 'instrument-selected' : ''} ${submitted ? 'instrument-submitted' : ''}`}
      onClick={() => onSelect?.(instrument)}
    >
      <div className="tile-head">
        <span className="tile-symbol" aria-hidden="true">
          {instrument.symbol.slice(0, 3).toUpperCase()}
        </span>
        <span className="tile-name">{name}</span>
        {submitted && <span className="tile-badge">ZLECENIE ZŁOŻONE</span>}
      </div>
      <div className="tile-body">
        <div className="tile-row">
          <span className="tile-label">Trend</span>
          <span className="tile-value">{instrument.regime || '—'}</span>
        </div>
        <div className="tile-row">
          <span className="tile-label">Status</span>
          <StatusIndicator status={instrument.status} />
        </div>
        {setup && (
          <div className="tile-row">
            <span className="tile-label">Setup</span>
            <span className="tile-value">{setup}</span>
          </div>
        )}
        {isReady && (
          <div className="tile-row tile-strategy">
            <span className="tile-label">Strategia</span>
            <span className="tile-value">{strategyName}</span>
            <span className="strategy-pills">
              {evidence && evidencePill(evidence)}
              {!evidence && <span className="evidence-pill evidence-none">BRAK STRATEGII</span>}
            </span>
          </div>
        )}
        {instrument.correlation_warning && instrument.correlation_warning.length > 0 && (
          <div className="tile-row tile-correlation" title="Korelacja z innymi sygnałami grupy">
            <span className="tile-label">Korelacja</span>
            <span className="tile-value" aria-label="Ostrzeżenie korelacji">
              ⚠ {instrument.correlation_warning.join(', ')}
            </span>
          </div>
        )}
        {isWatch && instrument.watch_text && (
          <div className="tile-row tile-watch">
            <span className="tile-label">Obserwuj</span>
            <span className="tile-value">{instrument.watch_text}</span>
          </div>
        )}
        {!isReady && !isWatch && instrument.status === 'DATA_ERROR' && instrument.reason && (
          <div className="tile-row tile-error">
            <span className="tile-label">Błąd</span>
            <span className="tile-value">{instrument.reason}</span>
          </div>
        )}
        {instrument.group && (
          <div className="tile-row tile-group">
            <span className="tile-label">Grupa</span>
            <span className="tile-value">{GROUP_LABELS[instrument.group] || instrument.group}</span>
          </div>
        )}
        {isReady && instrument.atr_pct != null && (
          <div className="tile-row tile-atr">
            <span className="tile-label">ATR</span>
            <span className="tile-value">{formatPct(instrument.atr_pct)}</span>
          </div>
        )}
      </div>
    </button>
  );
}
