import { formatPrice, formatIsoShort } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';
import {
  lifecyclePl, directionPl, rrLabel,
} from '../../utils/marketStatusPl.js';

const STATUS_ORDER = [
  'ACTIVE', 'ENTRY_REACHED', 'TARGET_REACHED', 'CANDIDATE',
  'STOP_LOSS_REACHED', 'INVALIDATED', 'EXPIRED', 'CANCELLED', 'CLOSED',
];

function signalKey(s) {
  return s.signal_id || s.id || (s.instrument_id + '|' + s.strategy_id + '|' + String(s.created_at));
}

export default function SignalsPanel({ contract, onBack }) {
  const active = (contract && contract.active_signals) || [];
  const candidates = (contract && contract.candidates) || [];
  const statuses = (contract && contract.lifecycle_statuses) || {};

  const byStatus = {};
  for (const s of [...active, ...candidates]) {
    const st = s.lifecycle_status || (s.status || 'CANDIDATE');
    if (!byStatus[st]) byStatus[st] = [];
    byStatus[st].push(s);
  }

  return (
    <section className="ms-signals">
      <div className="ms-sub-header">
        <button type="button" onClick={onBack} className="btn-back">← Wróć</button>
        <h2>Sygnały i cykl życia</h2>
      </div>
      <p className="muted">
        Prezentacja wyłącznie z danych backendu (kontrakt publikacji). Brak automatycznego składania zleceń.
      </p>

      <div className="ms-signals-summary">
        {STATUS_ORDER.map((st) => {
          const list = byStatus[st] || [];
          const lab = lifecyclePl(st);
          return (
            <div key={st} className={`summary-pill ${lab.class}`}>
              <span className="count">{list.length}</span>
              <span className="label">{lab.label}</span>
            </div>
          );
        })}
        <div className="summary-pill summary-total">
          <span className="count">{active.length + candidates.length}</span>
          <span className="label">razem</span>
        </div>
      </div>

      {STATUS_ORDER.map((st) => {
        const list = (byStatus[st] || []).slice(0, 8);
        if (list.length === 0) return null;
        const lab = lifecyclePl(st);
        return (
          <div key={st} className="signals-section">
            <h3 className="section-title">{lab.label} <span className="count-badge">({list.length})</span></h3>
            <div className="signal-list">
              {list.map((s) => (
                <div key={signalKey(s)} className="signal-card">
                  <div className="sig-row">
                    <span className="sig-instrument">{formatSymbolName(s.instrument_id || s.symbol || '\u2014')}</span>
                    <span className="sig-strategy">{s.strategy_id || s.strategy || '\u2014'}</span>
                    <span className={`sig-dir ${s.direction === 'LONG' ? 'dir-long' : s.direction === 'SHORT' ? 'dir-short' : 'dir-none'}`}>
                      {s.direction || '\u2014'}
                    </span>
                    <span className={`badge ${lab.class}`}>{lab.label}</span>
                  </div>
                  <div className="sig-levels">
                    {s.entry != null ? <span className="lvl">E {formatPrice(s.instrument_id || s.symbol, s.entry)}</span> : null}
                    {s.stop_loss != null ? <span className="lvl sl">SL {formatPrice(s.instrument_id || s.symbol, s.stop_loss)}</span> : null}
                    {s.take_profit != null ? <span className="lvl tp">TP {formatPrice(s.instrument_id || s.symbol, s.take_profit)}</span> : null}
                    {s.rr != null ? <span className="lvl rr">{rrLabel(s.rr)}</span> : null}
                  </div>
                  <div className="sig-times">
                    <span className="meta">Utworzony: {formatIsoShort(s.created_at)}</span>
                    {s.activated_at && <span className="meta">Aktywowany: {formatIsoShort(s.activated_at)}</span>}
                    {s.valid_until && <span className="meta">Ważny do: {formatIsoShort(s.valid_until)}</span>}
                  </div>
                  {s.reason && <div className="sig-reason">{s.reason}</div>}
                  {s.events && s.events.length > 0 && (
                    <div className="sig-events">
                      <span className="ev-label">Zdarzenia:</span>
                      {s.events.slice(-5).map((e, i) => (
                        <span key={i} className="ev-chip">{e.event_type || e.type} {formatIsoShort(e.timestamp)}</span>
                      ))}
                    </div>
                  )}
                  {s.exit_reason && <div className="sig-exit">Powód zakończenia: {s.exit_reason}</div>}
                </div>
              ))}
              {(byStatus[st] || []).length > 8 && (
                <div className="more">… i jeszcze {(byStatus[st] || []).length - 8} więcej</div>
              )}
            </div>
          </div>
          )}
        )}
      </section>
    );
  }
