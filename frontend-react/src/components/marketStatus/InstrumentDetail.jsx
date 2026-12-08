import { useState, useEffect } from 'react';
import { useMarketData } from '../../hooks/useMarketData.js';
import PriceChart from '../chart/PriceChart.jsx';
import { formatSymbolName } from '../../config.js';
import { formatPrice } from '../../utils/format.js';
import { instrumentStatusPl } from '../../utils/marketStatusPl.js';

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
  const mtf = inst.multi_timeframe || {};
  const ticket = inst.order_ticket || signal || {};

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
            <p className="muted">Kierunek wyznaczany z analizy D1. Brak triggera H1 nie oznacza braku kierunku.</p>
          </div>
          <div className="card">
            <h3 className="card-title">Gotowość wejścia</h3>
            <span className="badge">{(signal.readiness || 'NO_SETUP') === 'READY' ? 'Gotowe wejście' : (signal.readiness || 'NO_SETUP') === 'WATCH' ? 'Obserwuj' : 'Brak setupu'}</span>
          </div>
        </div>
        <div className="ms-detail-col">
          <div className="card">
            <h3 className="card-title">Aktywny sygnał</h3>
            {signal.direction ? (
              <>
                <div className="sig-line"><span className="label">Entry:</span> <span className="value">{ticket.entry != null ? formatPrice(inst.symbol, ticket.entry) : '—'}</span></div>
                <div className="sig-line"><span className="label">Stop Loss:</span> <span className="value sl">{ticket.stop != null ? formatPrice(inst.symbol, ticket.stop) : '—'}</span></div>
                <div className="sig-line"><span className="label">Take Profit:</span> <span className="value tp">{ticket.tp != null ? formatPrice(inst.symbol, ticket.tp) : '—'}</span></div>
                <div className="sig-line"><span className="label">RR:</span> <span className="value">{ticket.rr != null ? 'RR ' + ticket.rr.toFixed(2) : '—'}</span></div>
              </>
            ) : (
              <span className="sig-none">Brak aktywnego sygnału</span>
            )}
          </div>
        </div>
        <div className="ms-detail-col ms-detail-col-wide">
          <div className="card chart-card">
            <h3 className="card-title">Wykres D1 — {formatSymbolName(xtb)}</h3>
            {chartErr ? (
              <div className="chart-empty">
                <p>Wykres niedostępny.</p>
                <p className="muted">{chartErr}</p>
              </div>
            ) : (
              <PriceChart chart={chart} signal={signal} loading={isLoadingChart} error={chartErr} symbol={inst.symbol} />
            )}
          </div>
        </div>
      </div>
</section>
  );
}
