import { formatPrice, formatIsoShort } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';
import {
  directionPl, setupQualityPl, readinessPl, instrumentStatusPl,
  evidencePl, rrLabel,
} from '../../utils/marketStatusPl.js';

export default function InstrumentRow({ instrument, onSelect }) {
  const signal = instrument.signal || {};
  const mtf = instrument.multi_timeframe || instrument.data_freshness || {};
  const dir = directionPl(signal.direction || instrument.regime);
  const quality = setupQualityPl(mtf.setup_quality || (signal.setup_quality || 'NONE'));
  const ready = readinessPl(mtf.entry_ready !== undefined ? (mtf.entry_ready ? 'READY' : 'NO_SETUP') : (signal.readiness || 'NO_SETUP'));
  const status = instrumentStatusPl(instrument.status);
  const ev = evidencePl(signal.evidence_status);
  const ticket = instrument.order_ticket || signal || {};

  return (
    <button
      type="button"
      className="instrument-row"
      aria-pressed={Boolean(instrument.selected)}
      onClick={() => onSelect?.(instrument)}
    >
      <div className="row-cell row-name">
        <span className="name">{formatSymbolName(instrument.symbol)}</span>
        <span className="group-badge">{instrument.group || '—'}</span>
      </div>

      <div className="row-cell row-status">
        <span className={`status-pill ${status.class}`} title={status.label}>
          {status.label}
        </span>
      </div>

      <div className="row-cell row-direction">
        <span className={`dir-pill ${dir.class}`} title={dir.label}>
          {dir.label}
        </span>
      </div>

      <div className="row-cell row-quality">
        <span className={`badge ${quality.class}`} title={quality.label}>
          {quality.label.split(': ')[1] || quality.label}
        </span>
      </div>

      <div className="row-cell row-readiness">
        <span className={`badge ${ready.class}`} title={ready.label}>
          {ready.label}
        </span>
      </div>

      <div className="row-cell row-levels">
        {ticket.entry != null ? (
          <span className="level">E {formatPrice(instrument.symbol, ticket.entry)}</span>
        ) : <span className="level empty">E —</span>}
        {ticket.stop != null ? (
          <span className="level sl">SL {formatPrice(instrument.symbol, ticket.stop)}</span>
        ) : <span className="level empty">SL —</span>}
        {ticket.tp != null ? (
          <span className="level tp">TP {formatPrice(instrument.symbol, ticket.tp)}</span>
        ) : <span className="level empty">TP —</span>}
        {ticket.rr != null ? <span className="rr">{rrLabel(ticket.rr)}</span> : null}
      </div>

      <div className="row-cell row-signal">
        {signal.direction ? (
          <span className="sig-active" title="Aktywny sygnał">
            {ev ? (
              <span>{ev.label} {ev.class ? '' : ''}</span>
            ) : (
              <span>Sygnał aktywny</span>
            )}
          </span>
        ) : (
          <span className="sig-none">Brak sygnału</span>
        )}
      </div>

      <div className="row-cell row-timeframes">
        <span className="tf">{mtf.timeframes ? mtf.timeframes.join(', ') : 'D1'}</span>
      </div>

      <div className="row-cell row-time">
        <span className="ts">{formatIsoShort(instrument.generated_at || instrument.last_bar_time || '—')}</span>
      </div>

      {instrument.warning && (
        <div className="row-cell row-warning" title={instrument.warning}>
          <span className="warn-dot" aria-hidden="true">!</span>
          <span className="warn-text">{instrument.warning}</span>
        </div>
      )}
    </button>
  );
}
