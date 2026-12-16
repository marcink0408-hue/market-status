import { formatPrice } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';

const STAGE_LABELS = {
  0: { id: 0, name: 'BRAK SETUPU', color: '#ef4444' },
  1: { id: 1, name: 'RADAR / IMPULS', color: '#f59e0b' },
  2: { id: 2, name: 'POTWIERDZENIE', color: '#f59e0b' },
  3: { id: 3, name: 'PEŁNE WYRÓWNANIE', color: '#22c55e' },
};

const LAMP_COLOR_ON = '#45e18c';   // zielony — warunek spełniony
const LAMP_COLOR_OFF = '#ff5147';  // czerwony — warunek niespełniony
const LAMP_COLOR_NA = '#6b6b6b';   // szary — brak danych

function lampsFor(checklist, insufficient) {
  if (insufficient) {
    return [
      { color: LAMP_COLOR_NA, title: 'Brak danych — nie wyliczono' },
      { color: LAMP_COLOR_NA, title: 'Brak danych — nie wyliczono' },
      { color: LAMP_COLOR_NA, title: 'Brak danych — nie wyliczono' },
    ];
  }
  if (!Array.isArray(checklist) || checklist.length === 0) {
    return [
      { color: LAMP_COLOR_NA, title: '—' },
      { color: LAMP_COLOR_NA, title: '—' },
      { color: LAMP_COLOR_NA, title: '—' },
    ];
  }
  return checklist.slice(0, 3).map((item) => ({
    color: item.met === true ? LAMP_COLOR_ON : LAMP_COLOR_OFF,
    title: item.met === true ? 'Spełniony' : 'Niespełniony',
  }));
}

export default function TrafficLightCard({ instrument }) {
  const name = formatSymbolName(instrument.symbol);
  const price = instrument.price != null ? formatPrice(instrument.symbol, instrument.price) : '—';
  const lastBar = instrument.last_bar_time || '—';
  const dataReliable = instrument.data_reliable !== false;
  const longStage = instrument.long_stage != null ? instrument.long_stage : 0;
  const shortStage = instrument.short_stage != null ? instrument.short_stage : 0;
  const longStageInfo = STAGE_LABELS[longStage] || STAGE_LABELS[0];
  const shortStageInfo = STAGE_LABELS[shortStage] || STAGE_LABELS[0];
  const longMissing = instrument.missing_long || [];
  const shortMissing = instrument.missing_short || [];

  const longLamps = lampsFor(instrument.checklist_long, instrument.long_insufficient_data);
  const shortLamps = lampsFor(instrument.checklist_short, instrument.short_insufficient_data);

  return (
    <section className="ms-instrument-card">
      <div className="card-header">
        <h3 className="card-symbol">{name}</h3>
        <div className="card-meta">
          <span className="price">Cena: {price}</span>
          <span className="last-bar">Ostatnia świeca D1: {lastBar}</span>
        </div>
        <div className="data-reliability">
          {dataReliable ? (
            <span className="reliable-ok">Dane wiarygodne</span>
          ) : (
            <span className="reliable-warn">Dane niewiarygodne</span>
          )}
        </div>
      </div>

      <div className="setup-section">
        <div className="setup-direction">
          <h4 className="setup-title">LONG</h4>
          <div className="traffic-light">
            <div className="light" style={{ background: longLamps[0].color }} title={longLamps[0].title} />
            <div className="light" style={{ background: longLamps[1].color }} title={longLamps[1].title} />
            <div className="light" style={{ background: longLamps[2].color }} title={longLamps[2].title} />
          </div>
          <div className="stage-info">
            <span className={`stage-label stage-${longStage}`} style={{ color: longStageInfo.color }}>
              {longStageInfo.name} — {longStage}/3
            </span>
          </div>
        </div>

        <div className="setup-direction">
          <h4 className="setup-title">SHORT</h4>
          <div className="traffic-light">
            <div className="light" style={{ background: shortLamps[0].color }} title={shortLamps[0].title} />
            <div className="light" style={{ background: shortLamps[1].color }} title={shortLamps[1].title} />
            <div className="light" style={{ background: shortLamps[2].color }} title={shortLamps[2].title} />
          </div>
          <div className="stage-info">
            <span className={`stage-label stage-${shortStage}`} style={{ color: shortStageInfo.color }}>
              {shortStageInfo.name} — {shortStage}/3
            </span>
          </div>
        </div>
      </div>

      <div className="checklist">
        <div className="checklist-direction">
          <h5>LONG — warunki:</h5>
          <ul>
            {(instrument.checklist_long || []).map((item, i) => (
              <li key={i} className={item.met ? 'met' : 'missing'}>
                {item.met ? '✓' : '○'} {item.name}
              </li>
            ))}
            {instrument.long_insufficient_data && (
              <li className="missing">⚠ Brak wystarczających danych do obliczenia wskaźników</li>
            )}
            {instrument.missing_long && instrument.missing_long.length > 0 && (
              <li className="missing-hint">Brakuje: {instrument.missing_long.join('; ')}</li>
            )}
          </ul>
        </div>
        <div className="checklist-direction">
          <h5>SHORT — warunki:</h5>
          <ul>
            {(instrument.checklist_short || []).map((item, i) => (
              <li key={i} className={item.met ? 'met' : 'missing'}>
                {item.met ? '✓' : '○'} {item.name}
              </li>
            ))}
            {instrument.short_insufficient_data && (
              <li className="missing">⚠ Brak wystarczających danych do obliczenia wskaźników</li>
            )}
            {instrument.missing_short && instrument.missing_short.length > 0 && (
              <li className="missing-hint">Brakuje: {instrument.missing_short.join('; ')}</li>
            )}
          </ul>
        </div>
      </div>
    </section>
  );
}