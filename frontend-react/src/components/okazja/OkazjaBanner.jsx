import { formatSymbolName } from '../../config.js';
import { statusPl } from '../../utils/format.js';

function dirPl(direction) {
  return direction === 'SHORT' ? 'SPRZEDAJ' : 'KUPNO';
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

export default function OkazjaBanner({ instrument, onEnter }) {
  const signal = instrument.signal || {};
  const evidence = signal.evidence_status;
  return (
    <div className="okazja-banner" role="alert" aria-live="polite">
      <span className="okazja-dot" aria-hidden="true"></span>
      <span className="okazja-text">
        OKAZJA:{' '}
        <b>{formatSymbolName(instrument.symbol)} {dirPl(signal.direction)}</b>{' '}
        {evidence && evidencePill(evidence)}
      </span>
      <button type="button" className="okazja-btn" onClick={onEnter} aria-label="Pokaż panel zlecenia">
        Pokaż zlecenie
      </button>
    </div>
  );
}
