import { useState, useEffect } from 'react';
import { formatSymbolName } from '../../config.js';
import { formatPrice, formatIsoShort } from '../../utils/format.js';
import { instrumentStatusPl } from '../../utils/marketStatusPl.js';

const STAGE_LABELS = {
  0: { id: 0, name: 'BRAK SETUPU', color: '#ef4444' },
  1: { id: 1, name: 'RADAR / IMPULS', color: '#f59e0b' },
  2: { id: 2, name: 'POTWIERDZENIE', color: '#f59e0b' },
  3: { id: 3, name: 'PEŁNE WYRÓWNANIE', color: '#22c55e' },
};

function stageInfo(stage) {
  return STAGE_LABELS[stage] || STAGE_LABELS[0];
}

function regimeLabel(regime) {
  if (regime === 'UP') return 'WZROSTOWY';
  if (regime === 'DOWN') return 'SPADKOWY';
  return 'NEUTRALNY';
}

function lamps(checklist, insufficient) {
  const LAMP_ON = '#45e18c';
  const LAMP_OFF = '#ff5147';
  const LAMP_NA = '#6b6b6b';
  if (insufficient) {
    return [null, null, null].map(() => ({ color: LAMP_NA, title: 'Brak danych — nie wyliczono' }));
  }
  if (!Array.isArray(checklist) || checklist.length === 0) {
    return [null, null, null].map(() => ({ color: LAMP_NA, title: '—' }));
  }
  return checklist.slice(0, 3).map((item) => ({
    color: item && item.met === true ? LAMP_ON : LAMP_OFF,
    title: item && item.met === true ? 'Spełniony' : 'Niespełniony',
  }));
}

export default function InstrumentDetail({ activeSymbol, onBack }) {
  const [symbol, setSymbol] = useState(activeSymbol || null);

  useEffect(() => {
    if (activeSymbol) setSymbol(activeSymbol);
  }, [activeSymbol]);

  const inst = null; // detailed view relies on table data passed externally

  return (
    <section className="ms-detail">
      <div className="ms-detail-header">
        <button type="button" onClick={onBack} className="btn-back">← Powrót do tabeli sygnałów</button>
        <div className="ms-detail-head">
          <h1 className="ms-detail-title">Szczegóły instrumentu</h1>
        </div>
      </div>
      <p className="muted">Szczegółowe informacje o instrumentach są dostępne bezpośrednio w tabeli sygnałów na ekranie głównym.</p>
    </section>
  );
}
