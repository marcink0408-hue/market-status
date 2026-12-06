import { useState, useEffect } from 'react';
import InstrumentPanel from '../instruments/InstrumentPanel.jsx';
import PriceChart from '../chart/PriceChart.jsx';
import HistoryTab from '../history/HistoryTab.jsx';

export default function MainWorkspace({
  instruments,
  activeSymbol,
  charts,
  history,
  loadChart,
}) {
  const [tab, setTab] = useState('tiles');
  const [selectedInstrument, setSelectedInstrument] = useState(null);

  const instrument =
    instruments.find((i) => String(i.symbol).toLowerCase() === String(activeSymbol).toLowerCase()) ||
    null;

  useEffect(() => {
    if (instrument && charts[instrument.xtb_symbol] == null) {
      void loadChart(instrument.xtb_symbol);
    }
  }, [instrument, charts, loadChart]);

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
          {instrument ? (
            <PriceChart chart={charts[instrument.xtb_symbol || instrument.symbol]} />
          ) : (
            <div className="empty">Wybierz instrument, aby wyświetlić wykres.</div>
          )}
        </div>
      )}
      {tab === 'history' && <HistoryTab history={history} />}
    </div>
  );
}
