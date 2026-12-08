import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'node:path';
import React from 'react';
import PriceChart from '../src/components/chart/PriceChart.jsx';

const OUTPUT = path.join(process.cwd(), '..', 'output');

function chartJson(symbol) {
  const xtb = { us500: 'US500', uk100: 'UK100', eurusd: 'EURUSD', usdjpy: 'USDJPY', gold: 'GOLD' }[symbol];
  return JSON.parse(fs.readFileSync(path.join(OUTPUT, 'chart', xtb + '.json'), 'utf-8'));
}

function renderChart(symbol, signal) {
  const chart = chartJson(symbol);
  return render(React.createElement(PriceChart, { chart: chart, signal: signal, symbol: symbol, loading: false, error: null }));
}

describe('PriceChart (wykres)', () => {
  it('renderuje wykres z swiecami i liniami poziomymi', () => {
    const { container } = renderChart('gold', null);
    const svg = container.querySelector('.price-chart-svg svg');
    expect(svg).toBeTruthy();
    const candles = svg.querySelectorAll('line, rect');
    expect(candles.length).toBeGreaterThanOrEqual(50);
  });

  it('linia "Ostatnie zamkniecie" ma data-value rowne zamknieciu ostatniej swiecy zbioru', () => {
    const { container } = renderChart('gold', null);
    const svg = container.querySelector('.price-chart-svg svg');
    const closeText = [...svg.querySelectorAll('text')].find((t) =>
      String(t.textContent).startsWith('Ostatnie zamknięcie'),
    );
    expect(closeText).toBeTruthy();
    const closeLines = svg.querySelectorAll('line[stroke="#ffffff"]');
    expect(closeLines.length).toBeGreaterThanOrEqual(1);
    const lastClose = chartJson('gold').last_close;
    const found = Array.from(closeLines).some((ln) => {
      const dv = ln.getAttribute('data-value');
      return dv != null && Math.abs(parseFloat(dv) - lastClose) < 1e-6;
    });
    expect(found).toBe(true);
  });

  it('gdy brak sygnalu READY, w DOM nie ma Wejścia/SL/TP', () => {
    const { container } = renderChart('uk100', null);
    const svg = container.querySelector('.price-chart-svg svg');
    const html = svg.innerHTML;
    expect(html).not.toContain('Wejście');
    expect(html).not.toContain('SL');
    expect(html).not.toContain('TP');
  });

  it('kontener wykresu ma user-select: none', () => {
    const { container } = renderChart('gold', null);
    const el = container.querySelector('.price-chart-svg');
    expect(el).toBeTruthy();
    const style = window.getComputedStyle(el);
    expect(style.userSelect).toBe('none');
  });
});
