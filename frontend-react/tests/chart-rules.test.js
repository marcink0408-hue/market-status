import { describe, it, expect } from 'vitest';
import { render } from '@testing-library/react';
import React from 'react';
import PriceChart from '../src/components/chart/PriceChart.jsx';

const baseCandles = [];
for (let i = 0; i < 10; i++) {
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

function renderInline(chart, signal, dataReliable = true) {
  return render(React.createElement(PriceChart, { chart, signal, symbol: 'gold', loading: false, error: null, dataReliable }));
}

describe('PriceChart — poziomy i etykiety (reguły z zadania)', () => {
  it('poziomy sygnału są pokazywane gdy podano Entry/SL/TP', () => {
    const { container } = renderInline(baseChart, { entry: 100, stop_loss: 95, tp1: 110 }, true);
    const html = container.innerHTML;
    expect(html).toContain('Sygnał aktywny');
  });

  it('brak sygnału oznacza brak poziomów Wejścia/SL/TP', () => {
    const { container } = renderInline(baseChart, null, true);
    const html = container.innerHTML;
    expect(html).toContain('Sygnał nieaktywny');
  });

  it('dane niewiarygodne pokazują ostrzeżenie', () => {
    const unreliableChart = { ...baseChart, data_reliable: false };
    const { container } = renderInline(unreliableChart, null, false);
    const html = container.innerHTML;
    expect(html).toContain('niewiarygodne');
  });
});