import { useState, useEffect } from 'react';
import { useMarketData } from '../../hooks/useMarketData.js';
import PriceChart from '../chart/PriceChart.jsx';
import { formatSymbolName } from '../../config.js';
import { formatPrice, formatIsoShort } from '../../utils/format.js';
import { instrumentStatusPl } from '../../utils/marketStatusPl.js';

const STRATEGY_LABELS = {
  trend_pullback_ema: 'Trend Pullback EMA',
  breakout_donchian: 'Breakout Donchian',
  pattern_inside_bar: 'Pattern Inside Bar',
  ichi_supertrend: 'ICHI SuperTrend',
};

const ICHI_STAGES = [
  { id: 0, name: 'BRAK TRENDU', desc: 'Warunki kierunkowe nie spełnione' },
  { id: 1, name: 'ROZPOZNANIE TRENDU', desc: 'Ichimoku wskazuje kierunek' },
  { id: 2, name: 'SUPERTREND', desc: 'Kierunek SuperTrend zgodny' },
  { id: 3, name: 'COFNIĘCIE / RETEST', desc: 'Czekanie na strefę EMA 65' },
  { id: 4, name: 'SETUP', desc: 'Warunki wejścia spełnione' },
  { id: 5, name: 'GOTOWY', desc: 'ENTRY / SL / TP wyznaczone' },
  { id: 6, name: 'AKTYWNY', desc: 'Sygnał w cyklu życia' },
  { id: 7, name: 'UNIĄDZIONY', desc: 'Warunki przestały obowiązywać' },
];

export default function InstrumentDetail({ activeSymbol, onBack }) {
  const { charts, chartLoading, chartError, loadChart, instruments } = useMarketData();
  const [symbol, setSymbol] = useState(activeSymbol || null);

  useEffect(() => {
    if (activeSymbol) setSymbol(activeSymbol);
  }, [activeSymbol]);

  useEffect(() => {
    const inst = instruments.find((i) => String(i.symbol).toLowerCase() === String(symbol).toLowerCase());
    if (inst) {
      const key = inst.xtb_symbol || inst.symbol;
      if (!charts[key]) void loadChart(key);
    }
  }, [symbol, charts, loadChart, instruments]);

  const inst = instruments.find((i) => String(i.symbol).toLowerCase() === String(symbol).toLowerCase());
  if (!inst) {
    return (
      <section className="ms-detail">
        <h2>Wybierz instrument</h2>
        <p>Nie wybrano instrumentu do analizy.</p>
      </section>
    );
  }

  const xtb = inst.xtb_symbol || inst.symbol;
  const chart = charts[xtb];
  const cl = chartLoading || {}; const ce = chartError || {};
  const isLoadingChart = Boolean(cl[xtb]) && !chart;
  const chartErr = ce[xtb] || (inst.status === 'DATA_ERROR' ? 'Brak danych dla tego instrumentu' : null);
  const signal = inst.signal || {};
  const strategies = inst.strategies || [];
  const ichiSignal = strategies.find((s) => s.strategy_id === 'ichi_supertrend') || null;
  const ichiStage = ichiSignal?.signal?.stage ?? 0;
  const ichiDirection = ichiSignal?.direction || 'NONE';

  return (
    <section className="ms-detail">
      <div className="ms-detail-header">
        <button type="button" onClick={onBack} className="btn-back">← Powrót do panelu</button>
        <div className="ms-detail-head">
          <h1 className="ms-detail-title">{formatSymbolName(inst.symbol)} <span className="xtb">({xtb})</span></h1>
          <span className="status-pill">{instrumentStatusPl(inst.status).label}</span>
        </div>
        <div className="ms-detail-actions">
          <select
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="symbol-select"
            aria-label="Wybór instrumentu"
          >
            {instruments.map((i) => (
              <option key={i.symbol} value={i.symbol}>
                {formatSymbolName(i.symbol)} ({i.xtb_symbol || i.symbol})
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="ms-detail-grid">
        <div className="ms-detail-col">
          <div className="card">
            <h3 className="card-title">Kierunek rynku</h3>
            <span className="dir-pill">{inst.regime === 'UP' ? 'WZROSTOWY' : inst.regime === 'DOWN' ? 'SPADKOWY' : 'BOCZNY'}</span>
            <p className="muted">Kierunek wyznaczany z analizy D1.</p>
          </div>
          <div className="card">
            <h3 className="card-title">Cena aktualna</h3>
            <div className="sig-line">
              <span className="label">Cena:</span>
              <span className="value">{inst.price != null ? formatPrice(inst.symbol, inst.price) : '—'}</span>
            </div>
            <div className="sig-line">
              <span className="label">Ostatnia aktualizacja:</span>
              <span className="value">{formatIsoShort(inst.last_bar_time || inst.generated_at || '—')}</span>
            </div>
          </div>
        </div>

        <div className="ms-detail-col">
          <div className="card">
            <h3 className="card-title">ICHI — Etapy setupu</h3>
            <div className="ichi-stepper">
              {ICHI_STAGES.map((stage) => {
                const isCompleted = ichiStage > stage.id;
                const isActive = ichiStage === stage.id;
                return (
                  <div key={stage.id} className={`ichi-stage ${isCompleted ? 'completed' : ''} ${isActive ? 'active' : ''}`}>
                    <div className="stage-number">{stage.id + 1}</div>
                    <div className="stage-label">
                      {stage.name}
                      <span>{stage.desc}</span>
                    </div>
                  </div>
                );
              })}
            </div>
            {ichiSignal && (
              <div className="sig-reason">
                Kierunek: {ichiDirection} · {ichiSignal.rejection_reason || 'Brak blokad'}
              </div>
            )}
          </div>
          <div className="card">
            <h3 className="card-title">Wszystkie strategie</h3>
            <div className="strategy-list">
              {strategies.map((s) => (
                <div key={s.strategy_id} className="strategy-row">
                  <span className="strategy-name">{STRATEGY_LABELS[s.strategy_id] || s.strategy_id}</span>
                  <span className={`conformity ${s.is_ready ? 'ready' : s.conformity_pct >= 60 ? 'watch' : 'none'}`}>
                    {s.conformity_pct.toFixed(0)}% {s.is_ready ? 'GOTOWY' : s.conformity_pct >= 60 ? 'OBSERWACJA' : 'BRAK'}
                  </span>
                  <span className={s.is_ready ? 'ready' : 'none'}>
                    {s.direction || '—'}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="ms-detail-col ms-detail-col-wide">
          <div className="card">
            <h3 className="card-title">Aktywny sygnał</h3>
            {signal.direction ? (
              <>
                <div className="sig-line"><span className="label">Kierunek:</span> <span className="value">{signal.direction}</span></div>
                <div className="sig-line"><span className="label">Entry:</span> <span className="value">{signal.entry != null ? formatPrice(inst.symbol, signal.entry) : '—'}</span></div>
                <div className="sig-line"><span className="label">Stop Loss:</span> <span className="value sl">{signal.stop_loss != null ? formatPrice(inst.symbol, signal.stop_loss) : '—'}</span></div>
                <div className="sig-line"><span className="label">Take Profit:</span> <span className="value tp">{signal.take_profit != null ? formatPrice(inst.symbol, signal.take_profit) : '—'}</span></div>
                <div className="sig-line"><span className="label">RR:</span> <span className="value">{signal.rr != null ? 'RR ' + signal.rr.toFixed(2) : '—'}</span></div>
                {signal.rejection_reason && (
                  <div className="sig-reason">{signal.rejection_reason}</div>
                )}
              </>
            ) : (
              <span className="sig-none">Brak aktywnego sygnału</span>
            )}
          </div>
          <div className="card chart-card">
            <h3 className="card-title">Wykres D1 — {formatSymbolName(xtb)}</h3>
            {chartErr ? (
              <div className="chart-empty">
                <p>Wykres niedostępny.</p>
                <p className="muted">{chartErr}</p>
              </div>
            ) : (
              <PriceChart chart={chart} signal={signal} loading={isLoadingChart} error={chartErr} symbol={inst.symbol} strategies={strategies} />
            )}
          </div>
        </div>
      </div>
    </section>
  );
}