import Lamp from './Lamp.jsx';
import { formatPrice } from '../../utils/format.js';

const STAGE_LABELS = {
  0: 'BRAK',
  1: 'OBSERWACJA',
  2: 'POTWIERDZENIE',
  3: 'PEŁNY SYGNAŁ',
};

const STATUS_COLORS = {
  AKTUALNE: '#22ff88',
  NIEAKTUALNE: '#ff2d3d',
  NIEWIARYGODNE: '#ff2d3d',
  'ZA MAŁO HISTORII': '#5b5f66',
};

export default function InstrumentCard({ instrument, timeframe, onSelect }) {
  const tf = instrument.getTimeframe(timeframe);
  const dataStatus = tf.data_status || 'NIEAKTUALNE';
  const statusReason = tf.status_reason || 'Brak danych';

  const longStage = tf.long?.stage || 0;
  const shortStage = tf.short?.stage || 0;

  const longLamps = tf.long?.lamps || [];
  const shortLamps = tf.short?.lamps || [];

  const longGreen = longLamps.filter(l => l.status === 'GREEN').length;
  const shortGreen = shortLamps.filter(l => l.status === 'GREEN').length;

  const price = tf.close;
  const st = tf.supertrend || {};
  const stColor = st.color || '—';
  const stValue = st.value != null ? st.value.toFixed(2) : '—';

  const activeLevel = tf.active_level || {};
  const activeLevelPrice = activeLevel.price != null ? activeLevel.price.toFixed(2) : '—';

  return (
    <article
      className="rp-card"
      onClick={() => onSelect?.(instrument.symbol)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => { if (e.key === 'Enter') onSelect?.(instrument.symbol); }}
    >
      <div className="rp-card-inner">
        <div className="rp-card-header">
          <div className="rp-card-name">{instrument.name}</div>
          <div className="rp-card-symbol">{instrument.symbol.toUpperCase()}</div>
        </div>

        <div className="rp-card-price">
          {price != null ? formatPrice(instrument.symbol, price) : '—'}
        </div>

        <div className="rp-card-status">
          <span className={`rp-status-pill ${dataStatus.toLowerCase().replace(' ', '_')}`} title={statusReason}>
            {dataStatus}
          </span>
        </div>

        <div className="rp-lamps-row">
          <div className="rp-lamp-group">
            <span className="rp-lamp-group-title">LONG</span>
            <div className="rp-lamps">
              {longLamps.map((l, i) => (
                <Lamp key={i} name={l.name} status={l.status} />
              ))}
            </div>
            <span className="rp-stage-count">{longGreen}/3</span>
          </div>

          <div className="rp-lamp-group">
            <span className="rp-lamp-group-title">SHORT</span>
            <div className="rp-lamps">
              {shortLamps.map((l, i) => (
                <Lamp key={i} name={l.name} status={l.status} />
              ))}
            </div>
            <span className="rp-stage-count">{shortGreen}/3</span>
          </div>
        </div>

        <div className="rp-card-stage">
          <span className="rp-stage-label">
            LONG: {STAGE_LABELS[longStage] || 'BRAK'}
          </span>
          <span className="rp-stage-label">
            SHORT: {STAGE_LABELS[shortStage] || 'BRAK'}
          </span>
        </div>

        <div className="rp-card-level">
          <span className="rp-level-label">Poziom aktywny:</span>
          <span className="rp-level-value">{activeLevelPrice}</span>
        </div>
      </div>
    </article>
  );
}