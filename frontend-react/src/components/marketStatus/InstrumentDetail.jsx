import { useEffect } from 'react';
import { formatPrice } from '../../utils/format.js';

const LAMP_COLORS = {
  GREEN: '#22ff88',
  RED: '#ff2d3d',
  GRAY: '#5b5f66',
};

const STAGE_LABELS = {
  0: 'BRAK',
  1: 'OBSERWACJA',
  2: 'POTWIERDZENIE',
  3: 'PEŁNY SYGNAŁ',
};

export default function InstrumentDetail({ symbol, instruments, timeframes, onBack }) {
  const inst = instruments.find(i => i.symbol === symbol);
  if (!inst) return null;

  const providerSymbol = inst.provider_symbol || '—';
  const price = inst.price;

  return (
    <section className="rp-detail">
      <div className="rp-detail-header">
        <button type="button" onClick={onBack} className="rp-btn-back">← Powrót do panelu</button>
        <div className="rp-detail-title">
          <h1>{inst.name}</h1>
          <div className="rp-detail-symbol">{inst.symbol.toUpperCase()} · {providerSymbol}</div>
        </div>
        <div className="rp-detail-price">
          {price != null ? <span className="rp-detail-value">{formatPrice(inst.symbol, price)}</span> : <span className="rp-muted">—</span>}
        </div>
      <div className="rp-detail-columns">
        {timeframes.map(tf => {
          const tfData = inst.getTimeframe(tf);
          const longStage = tfData.long?.stage || 0;
          const shortStage = tfData.short?.stage || 0;
          const st = tfData.supertrend || {};
          const active = tfData.active_level || {};
          const breakout = tfData.breakout_level || {};

          return (
            <div key={tf} className="rp-detail-col">
              <h2 className="rp-detail-tf">{tf}</h2>
              <div className="rp-detail-section">
                <h3>Lampki</h3>
                <div className="rp-detail-direction">
                  <strong>LONG — Etap {longStage}/3 — {STAGE_LABELS[longStage]}</strong>
                  <div className="rp-detail-lamps">
                    {(tfData.long?.lamps || []).map((l, i) => (
                      <div key={i} className="rp-detail-lamp">
                        <span className="rp-detail-lamp-name">{l.name}</span>
                        <span className="rp-detail-lamp-status" style={{ color: LAMP_COLORS[l.status] || '#5b5f66' }}>{l.status}</span>
                        {l.status === 'GREEN' && (
                          <span className="rp-detail-lamp-info">
                            przecięcie: {l.crossover_date || '—'} · świec: {l.bars_since_crossover ?? '—'} · cena: {l.crossover_price != null ? l.crossover_price.toFixed(2) : '—'} · kolejność: {l.order ?? '—'}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
                <div className="rp-detail-direction">
                  <strong>SHORT — Etap {shortStage}/3 — {STAGE_LABELS[shortStage]}</strong>
                  <div className="rp-detail-lamps">
                    {(tfData.short?.lamps || []).map((l, i) => (
                      <div key={i} className="rp-detail-lamp">
                        <span className="rp-detail-lamp-name">{l.name}</span>
                        <span className="rp-detail-lamp-status" style={{ color: LAMP_COLORS[l.status] || '#5b5f66' }}>{l.status}</span>
                        {l.status === 'GREEN' && (
                          <span className="rp-detail-lamp-info">
                            przecięcie: {l.crossover_date || '—'} · świec: {l.bars_since_crossover ?? '—'} · cena: {l.crossover_price != null ? l.crossover_price.toFixed(2) : '—'} · kolejność: {l.order ?? '—'}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
                  </div>
                  <div className="rp-detail-section">
                    <h3>Wskaźniki</h3>
                    <div className="rp-detail-row"><span className="rp-detail-label">EMA 9:</span> <span className="rp-detail-value">{tfData.ema9 != null ? formatPrice(inst.symbol, tfData.ema9) : '—'}</span></div>
                    <div className="rp-detail-row"><span className="rp-detail-label">EMA 107:</span> <span className="rp-detail-value">{tfData.ema107 != null ? formatPrice(inst.symbol, tfData.ema107) : '—'}</span></div>
                    <div className="rp-detail-row"><span className="rp-detail-label">EMA 200:</span> <span className="rp-detail-value">{tfData.ema200 != null ? formatPrice(inst.symbol, tfData.ema200) : '—'}</span></div>
                    <div className="rp-detail-row"><span className="rp-detail-label">SuperTrend:</span> <span className="rp-detail-value" style={{ color: st.color === 'bullish' ? '#22ff88' : '#ff2d3d' }}>{st.value != null ? formatPrice(inst.symbol, st.value) : '—'} ({st.color || '—'})</span></div>
                  </div>
              <div className="rp-detail-section">
                <h3>Poziomy</h3>
                {active.price != null ? (
                  <div className="rp-detail-level">
                    <strong>Active Level:</strong>
                    <div className="rp-detail-row"><span>Cena:</span> <span>{active.price != null ? formatPrice(inst.symbol, active.price) : '—'}</span></div>
                    <div className="rp-detail-row"><span>Kolor:</span> <span>{active.color || '—'}</span></div>
                    <div className="rp-detail-row"><span>Start:</span> <span>{active.start_date || '—'}</span></div>
                    <div className="rp-detail-row"><span>Koniec:</span> <span>{active.end_date || '—'}</span></div>
                    <div className="rp-detail-row"><span>Świec:</span> <span>{active.bars ?? '—'}</span></div>
                    <div className="rp-detail-row"><span>Aktywny:</span> <span>{String(active.is_active)}</span></div>
                    <div className="rp-detail-row"><span>Odległość %:</span> <span>{active.distance_pct != null ? active.distance_pct.toFixed(2) + '%' : '—'}</span></div>
                    <div className="rp-detail-row"><span>Odległość ATR:</span> <span>{active.distance_atr != null ? active.distance_atr.toFixed(2) : '—'}</span></div>
                    <div className="rp-detail-row"><span>Status:</span> <span>{active.status || 'BRAK POZIOMU'}</span></div>
                  </div>
                ) : <span className="rp-muted">Brak poziomu aktywnego</span>}
                {breakout.price != null ? (
                  <div className="rp-detail-level">
                    <strong>Breakout Level:</strong>
                    <div className="rp-detail-row"><span>Cena:</span> <span>{breakout.price != null ? formatPrice(inst.symbol, breakout.price) : '—'}</span></div>
                    <div className="rp-detail-row"><span>Kolor:</span> <span>{breakout.color || '—'}</span></div>
                    <div className="rp-detail-row"><span>Start:</span> <span>{breakout.start_date || '—'}</span></div>
                    <div className="rp-detail-row"><span>Koniec:</span> <span>{breakout.end_date || '—'}</span></div>
                    <div className="rp-detail-row"><span>Świec:</span> <span>{breakout.bars ?? '—'}</span></div>
                    <div className="rp-detail-row"><span>Aktywny:</span> <span>{String(breakout.is_active)}</span></div>
                    <div className="rp-detail-row"><span>Odległość %:</span> <span>{breakout.distance_pct != null ? breakout.distance_pct.toFixed(2) + '%' : '—'}</span></div>
                    <div className="rp-detail-row"><span>Odległość ATR:</span> <span>{breakout.distance_atr != null ? breakout.distance_atr.toFixed(2) : '—'}</span></div>
                    <div className="rp-detail-row"><span>Status:</span> <span>{breakout.status || 'BRAK POZIOMU'}</span></div>
                  </div>
                ) : <span className="rp-muted">Brak poziomu breakout</span>}
              </div>
              <div className="rp-detail-section">
                <h3>Status danych</h3>
                <div className="rp-detail-row"><span className="rp-detail-label">Status:</span> <span className="rp-detail-value">{tfData.data_status || '—'}</span></div>
                <div className="rp-detail-row"><span className="rp-detail-label">Powód:</span> <span className="rp-detail-value">{tfData.status_reason || '—'}</span></div>
                <div className="rp-detail-row"><span className="rp-detail-label">Ostatnia świeca:</span> <span className="rp-detail-value">{tfData.last_closed_bar || '—'}</span></div>
              </div>
            </div>
          );
        })}
      </div>
        </div>
      <p className="rp-disclaimer">Ceny mogą różnić się od XTB. Dane z Yahoo Finance są używane wyłącznie jako proxy.</p>
      </div>
    </section>
  );
}

