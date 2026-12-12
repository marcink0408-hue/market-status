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

function IchiMini({ instrument }) {
  const ichi = instrument?.ichi || {};
  const direction = ichi.direction || 'NONE';
  const stage = Number(ichi.stage) || 0;
  const invalidated = Boolean(ichi.invalidated);
  const waitPullback = Boolean(ichi.wait_pullback);
  const dirColor = direction === 'LONG' ? '#45e18c' : direction === 'SHORT' ? '#ff5147' : '#aaa4a4';
  const dirLabel = direction === 'LONG' ? 'KUPNO' : direction === 'SHORT' ? 'SPRZEDAŻ' : 'BRAK';
  const lit = invalidated || waitPullback ? [] : Array.from({ length: stage }, (_, i) => i + 1);
  return (
    <div className="tile-row tile-ichi">
      <span className="tile-label">ICHI</span>
      <span className="tile-value tile-ichi-direction" style={{ color: dirColor, fontWeight: 900 }}>
        {dirLabel} · {stage}/4
      </span>
      <div className="tile-ichi-lights">
        {[1, 2, 3, 4].map((s) => (
          <span
            key={s}
            className={`tile-ichi-light ${lit.includes(s) ? 'tile-ichi-light--lit' : ''} ${invalidated ? 'tile-ichi-light--invalidated' : ''} ${waitPullback ? 'tile-ichi-light--wait' : ''}`}
            style={{ '--light-color': dirColor }}
          />
        ))}
      </div>
    </div>
  );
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
        <IchiMini instrument={instrument} />
        {evidence && (
          <div className="tile-row tile-strategy">
            <span className="tile-label">Strategia</span>
            <span className="tile-value">{evidencePill(evidence)}</span>
          </div>
        )}
        {instrument.strategies && instrument.strategies.length > 0 && (
          <>
            <div className="tile-row tile-strategy">
              <span className="tile-label">Strategia</span>
              <span className="tile-value">
                {bestStrategyName}
                {bestStrategyStatus ? (
                  <span className={`evidence-pill evidence-${bestStrategyStatus.toLowerCase()}`}>
                    {bestStrategyStatus}
                  </span>
                ) : null}
              </span>
            </div>
            <div className="tile-row tile-conformity">
              <span className="tile-label">Zgodność</span>
              <span className="tile-value">
                <span className="conformity-bar">
                  <span
                    className="conformity-fill"
                    style={{ width: bestStrategyPct + '%' }}
                  />
                </span>
                {bestStrategyPct === 100 ? '100%' : bestStrategyPct + '%'}
                {bestStrategyMissing && bestStrategyPct < 100 ? (
                  <span className="conformity-missing"> · Brakuje: {bestStrategyMissing}</span>
                ) : null}
              </span>
            </div>
          </>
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
