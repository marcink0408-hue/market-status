import { useEffect, useMemo } from 'react';
import ProChart from '../chart/ProChart.jsx';
import IchTable from '../ichi/IchTable.jsx';
import IchDetail from '../ichi/IchDetail.jsx';
import { formatSymbolName } from '../../config.js';

export default function MainWorkspace({
  instruments,
  activeSymbol,
  onSelect,
  charts,
  chartLoading,
  chartError,
  loadChart,
}) {
  const instrument =
    instruments.find((i) => String(i.symbol).toLowerCase() === String(activeSymbol).toLowerCase()) ||
    null;

  const xtbKey = instrument ? (instrument.xtb_symbol || instrument.symbol) : null;
  const chartData = instrument ? charts[xtbKey] : null;
  const cl = chartLoading || {};
  const ce = chartError || {};
  const isLoading = instrument ? Boolean(cl[xtbKey]) : false;
  const err = instrument
    ? ce[xtbKey] ||
      (instrument.status === 'DATA_ERROR' ? 'Brak danych dla tego instrumentu' : null)
    : null;

  useEffect(() => {
    const key = instrument ? (instrument.xtb_symbol || instrument.symbol) : null;
    if (instrument && key && !charts[key] && !cl[key] && !ce[key]) {
      void loadChart(key);
    }
  }, [instrument, charts, cl, ce, loadChart]);

  const signal = instrument && instrument.status === 'READY' ? instrument.signal : null;
  const ichi = instrument?.ichi || null;

  if (!instrument) {
    return (
      <section className="chart-section">
        <div className="empty">Wybierz instrument, aby wyświetlić wykres.</div>
      </section>
    );
  }

  return (
    <section className="chart-section" aria-labelledby="chart-heading">
      <IchTable instruments={instruments} onSelect={onSelect} activeSymbol={activeSymbol} />
      <div className="ichi-detail-wrap">
        <IchDetail instrument={instrument} />
      </div>
      <h2 id="chart-heading" className="chart-title">
        Wykres — {formatSymbolName(instrument.xtb_symbol || instrument.symbol)} (D1)
      </h2>
      <ProChart instrument={instrument} ichi={ichi} chart={chartData} signal={signal} />
    </section>
  );
}
