import { formatSymbolName } from '../../config.js';
import { statusPl, formatPrice } from '../../utils/format.js';
import { opportunityDirectionPl } from '../../utils/opportunities.js';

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

export default function OkazjaBanner({ instrument, onEnter }) {
  const symbol = String(instrument.symbol || '').toLowerCase();
  const ticket = instrument.order_ticket || {};
  const direction = opportunityDirectionPl(instrument.direction || (instrument.signal && instrument.signal.direction));
  const evidence = instrument.evidence_status || (instrument.signal && instrument.signal.evidence_status);
  const entry = ticket.entry != null ? ticket.entry : (instrument.signal && instrument.signal.entry);
  const sl = ticket.sl != null ? ticket.sl : (instrument.signal && instrument.signal.stop);
  const tp = ticket.tp != null ? ticket.tp : (instrument.signal && instrument.signal.target);
  const valid = ticket.expiry_date ? `${ticket.expiry_date} ${ticket.expiry_time || ''}`.trim() : (instrument.signal && instrument.signal.valid_until ? String(instrument.signal.valid_until).slice(0, 16) : '—');
  return (
    <div className="okazja-banner" role="alert" aria-live="polite">
      <span className="okazja-dot" aria-hidden="true"></span>
      <span className="okazja-text">
        OKAZJA:{' '}
        <b>{formatSymbolName(instrument.symbol)} {direction}</b>{' '}
        {evidence && evidencePill(evidence)}
      </span>
      <span className="okazja-levels">
        wejście {formatPrice(symbol, entry)} · SL {formatPrice(symbol, sl)} · TP {formatPrice(symbol, tp)} · ważne do {valid}
      </span>
      <button type="button" className="okazja-btn" onClick={() => onEnter && onEnter(instrument)} aria-label="Pokaż panel zlecenia">
        Pokaż zlecenie
      </button>
    </div>
  );
}
