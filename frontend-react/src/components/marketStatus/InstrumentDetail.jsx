import { useState, useEffect } from 'react';
import { useMarketData } from '../../hooks/useMarketData.js';
import PriceChart from '../chart/PriceChart.jsx';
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

  const longStage = inst.long_stage != null ? inst.long_stage : 0;
  const shortStage = inst.short_stage != null ? inst.short_stage : 0;
  const longLI = stageInfo(longStage);
  const shortLI = stageInfo(shortStage);
  const longLamps = lamps(inst.checklist_long, inst.long_insufficient_data);
  const shortLamps = lamps(inst.checklist_short, inst.short_insufficient_data);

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

      {/* GÓRA STRONY — WYKRES NA CAŁĄ SZEROKOŚĆ */}
      <div className="detail-chart-wrap" style={{ width: '100%', height: 720 }}>
        <div className="card">
          <h3 className="card-title">Wykres D1 — {formatSymbolName(xtb)}</h3>
          {chartErr ? (
            <div className="chart-empty">
              <p>Wykres niedostępny.</p>
              <p className="muted">{chartErr}</p>
            </div>
          ) : (
            <PriceChart
              chart={chart}
              signal={signal}
              loading={isLoadingChart}
              error={chartErr}
              symbol={inst.symbol}
              timeframe="D1"
              dataReliable={inst.data_reliable}
            />
          )}
        </div>
      </div>
      {/* POD WYKRESEM — SEKCJE A–E W UKŁADZIE POZIOMYM */}
      <div className="ms-detail-sections">
        {/* A — Instrument i kierunek rynku */}
        <div className="ms-section card">
          <h3 className="card-title">Instrument i kierunek</h3>
          <div className="sig-line"><span className="label">Nazwa:</span> <span className="value">{formatSymbolName(inst.symbol)} <span className="xtb">({xtb})</span></span></div>
          <div className="sig-line"><span className="label">Kierunek rynku:</span> <span className={`value dir-${inst.regime}`}>{regimeLabel(inst.regime)}</span></div>
          <p className="muted">Kierunek wyznaczany z analizy D1.</p>
          <div className="sig-line"><span className="label">Cena aktualna:</span> <span className="value">{inst.price != null ? formatPrice(inst.symbol, inst.price) : '—'}</span></div>
          <div className="sig-line"><span className="label">Ostatnia aktualizacja:</span> <span className="value">{formatIsoShort(inst.last_bar_time || inst.generated_at || '—')}</span></div>
        </div>

        {/* B — LONG */}
        <div className="ms-section card">
          <h3 className="card-title">LONG</h3>
          <span className="ms-stage" style={{ color: longLI.color }}>{longLI.name} — {longStage}/3</span>
          <div className="ms-lamps">
            {longLamps.map((l, i) => (
              <span key={i} className="ms-lamp" style={{ background: l.color }} title={l.title} />
            ))}
          </div>
          {inst.missing_long && inst.missing_long.length > 0 && (
            <p className="muted ms-missing">Brakuje: {inst.missing_long.join('; ')}</p>
          )}
          {inst.long_insufficient_data && (
            <p className="muted ms-missing">Brak wystarczających danych do obliczenia wskaźników</p>
          )}
        </div>

        {/* C — SHORT */}
        <div className="ms-section card">
          <h3 className="card-title">SHORT</h3>
          <span className="ms-stage" style={{ color: shortLI.color }}>{shortLI.name} — {shortStage}/3</span>
          <div className="ms-lamps">
            {shortLamps.map((l, i) => (
              <span key={i} className="ms-lamp" style={{ background: l.color }} title={l.title} />
            ))}
          </div>
          {inst.missing_short && inst.missing_short.length > 0 && (
            <p className="muted ms-missing">Brakuje: {inst.missing_short.join('; ')}</p>
          )}
          {inst.short_insufficient_data && (
            <p className="muted ms-missing">Brak wystarczających danych do obliczenia wskaźników</p>
          )}
        </div>

        {/* D — Wskaźniki D1 */}
        <div className="ms-section card">
          <h3 className="card-title">Wskaźniki D1</h3>
          <div className="sig-line"><span className="label">EMA 200:</span> <span className="value">{inst.ema200 != null ? inst.ema200.toFixed(2) : '—'}</span></div>
          <div className="sig-line"><span className="label">EMA 9:</span> <span className="value">{inst.ema9 != null ? inst.ema9.toFixed(2) : '—'}</span></div>
          <div className="sig-line"><span className="label">EMA 107:</span> <span className="value">{inst.ema107 != null ? inst.ema107.toFixed(2) : '—'}</span></div>
          <div className="sig-line"><span className="label">SuperTrend:</span> <span className="value">{inst.supertrend_value != null ? inst.supertrend_value.toFixed(2) : '—'}</span></div>
          <div className="sig-line"><span className="label">ST kierunek:</span> <span className="value">{inst.supertrend_direction}</span></div>
        </div>

        {/* E — Aktywny sygnał */}
        <div className="ms-section card">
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
      </div>
    </section>
  );
}