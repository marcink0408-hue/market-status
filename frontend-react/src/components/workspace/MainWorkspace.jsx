import { useEffect, useMemo } from 'react';
import PriceChart from '../chart/PriceChart.jsx';
import { formatSymbolName } from '../../config.js';

export default function MainWorkspace({
  instruments,
  activeSymbol,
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

  if (!instrument) {
    return (
      <section className="bg-card rounded-xl border border-color shadow-card p-lg">
        <div className="empty-state">
          <div className="icon" aria-hidden="true">📊</div>
          <h3 className="font-head font-semibold text-lg text-primary">Wybierz instrument</h3>
          <p className="text-muted text-sm">Wybierz instrument z listy po lewej, aby wyświetlić wykres i sygnał.</p>
        </div>
      </section>
    );
  }

  return (
    <section className="bg-card rounded-xl border border-color shadow-card p-lg" aria-labelledby="chart-heading">
      <h2 id="chart-heading" className="font-head font-semibold text-lg text-primary mb-md">
        Wykres — {formatSymbolName(instrument.xtb_symbol || instrument.symbol)} (D1)
      </h2>
      <PriceChart
        chart={chartData}
        signal={signal}
        symbol={instrument.symbol}
        loading={isLoading && !chartData}
        error={err}
      />
    </section>
  );
}
