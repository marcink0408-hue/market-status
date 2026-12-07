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

  return (
    <button
      type="button"
      data-instrument={instrument.symbol}
      aria-pressed={selected}
      className={`instrument-tile ${selected ? 'instrument-selected' : ''}`}
      onClick={() => onSelect?.(instrument)}
    >
      <div className="tile-head">
        <span className="tile-name">{name}</span>
      </div>
      <div className="tile-body">
        <div className="tile-row">
          <span className="tile-label">Trend</span>
          <span className="tile-value">{trendPl(instrument.regime)}</span>
        </div>
        <div className="tile-row">
          <span className="tile-label">Status</span>
          <StatusIndicator status={instrument.status} />
        </div>
        {evidence && (
          <div className="tile-row tile-strategy">
            <span className="tile-label">Strategia</span>
            <span className="tile-value">{evidencePill(evidence)}</span>
          </div>
        )}
        {instrument.correlation_warning && instrument.correlation_warning.length > 0 && (
          <div className="tile-row tile-correlation" title="Korelacja z innymi sygnałami grupy">
            <span className="tile-label">Korelacja</span>
            <span className="tile-value" aria-label="Ostrzeżenie korelacji">
              ⚠ {instrument.correlation_warning.map((s) => formatSymbolName(s)).join(', ')}
            </span>
          </div>
        )}
        {isWatch && instrument.watch_text && (
          <div className="tile-row tile-watch">
            <span className="tile-label">Obserwuj</span>
            <span className="tile-value">{formatWatchText(instrument.symbol, instrument.watch_text)}</span>
          </div>
        )}
        {!isReady && !isWatch && instrument.status === 'DATA_ERROR' && instrument.reason && (
          <div className="tile-row tile-error">
            <span className="tile-label">Błąd</span>
            <span className="tile-value">{instrument.reason}</span>
          </div>
        )}
      </div>
    </button>
  );
}
