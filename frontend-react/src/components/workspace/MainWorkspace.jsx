import { useState, useEffect, useCallback, useMemo } from 'react';
import InstrumentPanel from '../instruments/InstrumentPanel.jsx';
import PriceChart from '../chart/PriceChart.jsx';
import HistoryTab from '../history/HistoryTab.jsx';
import { formatSymbolName } from '../../config.js';

const INSTRUMENT_ORDER = ['us500', 'uk100', 'eurusd', 'usdjpy', 'gold'];

export default function MainWorkspace({
  instruments,
  activeSymbol,
  charts,
  chartLoading,
  chartError,
  history,
  loadChart,
}) {
  const [tab, setTab] = useState('tiles');
  const [chartSymbol, setChartSymbol] = useState(null);

  const readyInstruments = instruments.filter((i) => i.status === 'READY');

  // Domyślny instrument wykresu: pierwszy READY, w ostatniej kolejności gold
  const defaultChartSymbol = useMemo(() => {
    const firstReady = readyInstruments[0]?.symbol;
    if (firstReady && firstReady !== 'gold') return firstReady;
    const gold = instruments.find((i) => i.symbol === 'gold');
    return gold ? 'gold' : firstReady || (instruments[0]?.symbol || null);
  }, [instruments, readyInstruments]);

  useEffect(() => {
    if (chartSymbol == null) setChartSymbol(defaultChartSymbol);
  }, [chartSymbol, defaultChartSymbol]);

  const instrument =
    instruments.find((i) => String(i.symbol).toLowerCase() === String(chartSymbol).toLowerCase()) ||
    null;

  const xtbKey = instrument ? (instrument.xtb_symbol || instrument.symbol) : null;
  const chartData = instrument ? charts[xtbKey] : null;
  const cl = chartLoading || {};
  const ce = chartError || {};
  const isLoading = instrument ? Boolean(cl[xtbKey]) : false;
  const err = instrument ? ce[xtbKey] : null;

  const handleLoadChart = useCallback((symbol) => {
    setChartSymbol(symbol);
    void loadChart(symbol);
  }, [loadChart]);

  useEffect(() => {
    const key = instrument ? (instrument.xtb_symbol || instrument.symbol) : null;
    if (instrument && key && !charts[key] && !cl[key] && !ce[key]) {
      void loadChart(key);
    }
  }, [instrument, charts, cl, ce, loadChart]);

  return (
    <div className="workspace">
      <div className="workspace-tabs">
        <button
          type="button"
          className={`tab-btn ${tab === 'tiles' ? 'tab-active' : ''}`}
          onClick={() => setTab('tiles')}
        >
          Kafelki
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === 'chart' ? 'tab-active' : ''}`}
          onClick={() => setTab('chart')}
        >
          Wykres
        </button>
        <button
          type="button"
          className={`tab-btn ${tab === 'history' ? 'tab-active' : ''}`}
          onClick={() => setTab('history')}
        >
          Historia
        </button>
      </div>

      {tab === 'tiles' && (
        <InstrumentPanel instruments={instruments} activeSymbol={activeSymbol} />
      )}
      {tab === 'chart' && (
        <div className="chart-panel">
          <div className="chart-selector">
            <label className="chart-selector-label">Instrument:</label>
            <select
              className="chart-selector-select"
              value={chartSymbol || ''}
              onChange={(e) => handleLoadChart(e.target.value)}
            >
              {INSTRUMENT_ORDER.map((sym) => {
                const inst = instruments.find((i) => i.symbol === sym);
                const label = inst ? formatSymbolName(sym) : sym.toUpperCase();
                return (
                  <option key={sym} value={sym}>
                    {label} ({inst ? inst.status : '—'})
                  </option>
                );
              })}
            </select>
          </div>
          {instrument ? (
            <PriceChart
              chart={chartData}
              signal={instrument.signal || null}
              loading={isLoading && !chartData}
              error={err || (instrument.status === 'DATA_ERROR' ? 'Brak danych dla tego instrumentu' : null)}
              decimals={
                { us500: 2, uk100: 2, eurusd: 5, usdjpy: 3, gold: 3 }[instrument.symbol] || 2
              }
            />
          ) : (
            <div className="empty">Wybierz instrument, aby wyświetlić wykres.</div>
          )}
        </div>
      )}
      {tab === 'history' && <HistoryTab history={history} />}
    </div>
  );
}
