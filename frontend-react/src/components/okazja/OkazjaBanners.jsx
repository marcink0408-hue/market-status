import { formatSymbolName } from '../../config.js';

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

export default function OkazjaBanners({ instruments, onEnter }) {
  // Sortuj: KANDYDAT primeiro, potem OBSERWACJA
  const sorted = [...instruments].sort((a, b) => {
    const rank = (s) => {
      const e = s.signal?.evidence_status;
      if (e === 'KANDYDAT') return 0;
      if (e === 'OBSERWACJA') return 1;
      return 2;
    };
    return rank(a) - rank(b);
  });

  return (
    <div className="okazja-banners" role="alert" aria-live="polite">
      {sorted.map((instrument) => {
        const signal = instrument.signal || {};
        const dir = signal.direction === 'SHORT' ? 'SPRZEDAJ' : 'KUPNO';
        const strategyName = signal.strategy || '—';
        const evidence = signal.evidence_status;
        return (
          <div
            key={instrument.symbol}
            className="okazja-banner"
          >
            <span className="okazja-dot" aria-hidden="true"></span>
            <span className="okazja-text">
              OKAZJA:{' '}
              <b>{formatSymbolName(instrument.symbol)} {dir}</b> (
              {signal.type || '—'})
              {' · '}
              {strategyName}
              {evidence && evidencePill(evidence)}
            </span>
            <button
              type="button"
              className="okazja-btn"
              onClick={() => onEnter(instrument)}
              aria-label={`Pokaż panel zlecenia dla ${instrument.symbol}`}
            >
              Pokaż zlecenie
            </button>
          </div>
        );
      })}
    </div>
  );
}