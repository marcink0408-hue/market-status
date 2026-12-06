import { formatSymbolName } from '../../config.js';

export default function OkazjaBanner({ instrument, onEnter }) {
  const dir =
    instrument.signal?.direction === 'SHORT' ? 'SPRZEDAJ' : 'KUPNO';
  return (
    <div className="okazja-banner" role="alert" aria-live="polite">
      <span className="okazja-dot" aria-hidden="true"></span>
      <span className="okazja-text">
        OKAZJA:{' '}
        <b>{formatSymbolName(instrument.symbol)} {dir}</b> (
        {instrument.signal?.type || '—'})
      </span>
      <button type="button" className="okazja-btn" onClick={onEnter} aria-label="Pokaż panel zlecenia">
        Pokaż zlecenie
      </button>
    </div>
  );
}
