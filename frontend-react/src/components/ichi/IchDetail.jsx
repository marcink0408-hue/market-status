import { formatPrice } from '../../utils/format.js';

const STAGE_LABELS = { 1: 'OBSERWACJA', 2: 'OSTRZEŻENIE 1', 3: 'OSTRZEŻENIE 2', 4: 'WEJŚCIE' };

export default function IchDetail({ instrument }) {
  const ichi = instrument?.ichi || {};
  const direction = ichi.direction || 'NONE';
  const stage = Number(ichi.stage) || 0;
  const invalidated = Boolean(ichi.invalidated);
  const waitPullback = Boolean(ichi.wait_pullback);
  const order = ichi.order || null;
  const conditions = ichi.conditions || [];

  const dirColor = direction === 'LONG' ? '#45e18c' : direction === 'SHORT' ? '#ff5147' : '#aaa4a4';

  if (!instrument) return null;

  return (
    <section className="ichi-detail">
      <div className="ichi-detail-head">
        <h3 className="ichi-detail-title">
          {instrument.symbol.toUpperCase()} · ICHI_ST
          <span className="ichi-detail-stage-badge" style={{ color: dirColor }}>
            {direction} · {stage}/4
          </span>
        </h3>
        {invalidated && (
          <span className="ichi-detail-tag tag-invalidated">UNIEWAŻNIONE</span>
        )}
        {waitPullback && !invalidated && (
          <span className="ichi-detail-tag tag-wait">CZEKAJ NA KOREKTĚ</span>
        )}
        {stage === 4 && !invalidated && (
          <span className="ichi-detail-tag tag-entry">WEJŚCIE</span>
        )}
      </div>

      <div className="ichi-detail-conditions">
        <h4 className="ichi-detail-sub">Warunki etapów</h4>
        <div className="ichi-condition-grid">
          {[1, 2, 3, 4].map((s) => {
            const stageConds = conditions.filter((c) => c.stage === s);
            const stageActive = stage >= s;
            const allMet = stageConds.length > 0 && stageConds.every((c) => c.met);
            return (
              <div key={s} className={`ichi-stage-block ${stageActive ? 'ichi-stage-block--active' : ''} ${allMet ? 'ichi-stage-block--met' : ''}`}>
                <span className="ichi-stage-block-title">{STAGE_LABELS[s]}</span>
                {stageConds.length === 0 && (
                  <span className="ichi-stage-block-empty">— warunki nie zdefiniowane (etap nieaktywny)</span>
                )}
                {stageConds.map((c, i) => (
                  <div key={i} className="ichi-condition-row">
                    <span className={`ichi-condition-icon ${c.met ? 'met' : 'unmet'}`}>
                      {c.met ? '✓' : '✗'}
                    </span>
                    <span className="ichi-condition-label">{c.label}</span>
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      </div>

      {stage === 4 && order && (
        <div className="ichi-detail-order">
          <h4 className="ichi-detail-sub">Parametry zlecenia</h4>
          <div className="ichi-order-grid">
            <div className="ichi-order-field">
              <span className="ichi-order-label">Wejście</span>
              <span className="ichi-order-value">{formatPrice(instrument.symbol, order.entry)}</span>
            </div>
            <div className="ichi-order-field">
              <span className="ichi-order-label">SL</span>
              <span className="ichi-order-value">{formatPrice(instrument.symbol, order.sl)}</span>
            </div>
            <div className="ichi-order-field">
              <span className="ichi-order-label">TP</span>
              <span className="ichi-order-value">{formatPrice(instrument.symbol, order.tp)}</span>
            </div>
            <div className="ichi-order-field">
              <span className="ichi-order-label">Ważność</span>
              <span className="ichi-order-value">{order.valid_until ? order.valid_until.slice(0, 10) : '—'}</span>
            </div>
          </div>
          {order.reason && (
            <p className="ichi-order-reason">{order.reason}</p>
          )}
        </div>
      )}
    </section>
  );
}