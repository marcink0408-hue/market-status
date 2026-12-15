import { describe, it, expect } from 'vitest';
import { render } from '@testing-library/react';
import React from 'react';
import PriceChart from '../src/components/chart/PriceChart.jsx';

const baseCandles = [];
for (let i = 0; i < 100; i++) {
  baseCandles.push({ time: `2026-01-${String(5 + i).padStart(2, '0')}`, o: 100, h: 102, l: 98, c: 100 });
}

const baseChart = {
  instrument_id: 'gold',
  instrument_name: 'GOLD',
  xtb_symbol: 'GOLD',
  interval: 'D1',
  decimals: 2,
  last_bar_date: '2026-01-14',
  last_update: '2026-01-14T00:00:00Z',
  last_close: 100,
  data_reliable: true,
  data_complete: true,
  error: null,
  candles: baseCandles,
};

function renderChart(chart, signal, dataReliable = true) {
  return render(React.createElement(PriceChart, { chart: chart, signal: signal, symbol: 'gold', loading: false, error: null, dataReliable }));
}

describe('PriceChart (wykres ECharts)', () => {
  it('renderuje wykres z danymi świecowymi', () => {
    const { container } = renderChart(baseChart, null);
    // ECharts renders to a div with the chart; check container exists
    expect(container).toBeTruthy();
    // Check that ReactECharts component is rendered
    expect(container.querySelector('.price-chart')).toBeTruthy();
  });

  it('pokazuje poziomy sygnału gdy sygnał jest aktywny', () => {
    const { container } = renderChart(baseChart, {
      entry: 100,
      stop_loss: 95,
      tp1: 110,
      status: 'ACTIVE',
      lifecycle_status: 'ACTIVE',
    }, true);
    const html = container.innerHTML;
    expect(html).toContain('Sygnał aktywny');
  });

  it('nie pokazuje poziomów sygnału gdy brak sygnału', () => {
    const { container } = renderChart(baseChart, null, false);
    const html = container.innerHTML;
    expect(html).toContain('Sygnał nieaktywny');
  });

  it('pokazuje ostrzeżenie gdy dane są niewiarygodne', () => {
    const unreliableChart = { ...baseChart, data_reliable: false };
    const { container } = renderChart(unreliableChart, null, false);
    const html = container.innerHTML;
    expect(html).toContain('niewiarygodne');
  });
});
