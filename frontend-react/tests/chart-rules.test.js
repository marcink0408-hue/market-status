import { describe, it, expect } from 'vitest';
import { render, fireEvent } from '@testing-library/react';
import * as path from 'node:path';
import React from 'react';
import PriceChart from '../src/components/chart/PriceChart.jsx';

const OUTPUT = path.join(process.cwd(), '..', 'output');

describe('PriceChart — poziomy i etykiety (reguły z zadania)', () => {
  const baseCandles = [];
  for (let i = 0; i < 10; i++) {
    baseCandles.push({ time: `2026-01-${String(5 + i).padStart(2, '0')}`, o: 100, h: 102, l: 98, c: 100 });
  }
  const baseChart = {
    symbol: 'gold', xtb_symbol: 'GOLD', decimals: 2, last_close: 100, last_bar_date: '2026-01-14',
    candles: baseCandles,
  };

  function chartJson(symbol) {
    const fs = require('fs');
    const xtb = { us500: 'US500', uk100: 'UK100', eurusd: 'EURUSD', usdjpy: 'USDJPY', gold: 'GOLD' }[symbol];
    return JSON.parse(fs.readFileSync(path.join(OUTPUT, 'chart', xtb + '.json'), 'utf-8'));
  }
  function renderChart(symbol, signal) {
    const chart = chartJson(symbol);
    return render(React.createElement(PriceChart, { chart, signal, symbol: symbol, loading: false, error: null }));
  }
  function renderInline(chart, signal) {
    return render(React.createElement(PriceChart, { chart, signal, symbol: 'gold', loading: false, error: null }));
  }

  function levelTexts(svg) {
    return Array.from(svg.querySelectorAll('text')).map((t) => t.textContent);
  }

  it('(a) poziom spoza zakresu osi cen nie występuje w DOM (przypadek brzegowy rysowany)', () => {
    const maxHigh = Math.max(...baseCandles.map((c) => c.h));
    const { container } = renderInline(baseChart, { entry: 1e6, stop: 1e6, target: 1e6 });
    const svg = container.querySelector('.price-chart-svg svg');
    expect(levelTexts(svg).some((t) => t.startsWith('Wejście'))).toBe(false);
    expect(svg.innerHTML).not.toContain('#bb86fc');
    const { container: c2 } = renderInline(baseChart, { entry: maxHigh, stop: maxHigh, target: maxHigh });
    const svg2 = c2.querySelector('.price-chart-svg svg');
    expect(levelTexts(svg2).some((t) => t.startsWith('Wejście'))).toBe(true);
  });

  it('(b) etykiety poziomów bliżej niż 14 px są rozsuwane o co najmniej 14 px', () => {
    const { container } = renderInline(baseChart, { entry: 100, stop: 100.2, target: 110 });
    const svg = container.querySelector('.price-chart-svg svg');
    const texts = levelTexts(svg);
    const wej = texts.find((t) => t.startsWith('Wejście'));
    const sl = texts.find((t) => t.startsWith('Stop Loss'));
    expect(wej).toBeTruthy();
    expect(sl).toBeTruthy();
    const wejEl = [...svg.querySelectorAll('text')].find((t) => t.textContent === wej);
    const slEl = [...svg.querySelectorAll('text')].find((t) => t.textContent === sl);
    const dy = Math.abs(parseFloat(wejEl.getAttribute('y')) - parseFloat(slEl.getAttribute('y')));
    expect(dy).toBeGreaterThanOrEqual(14);
  });

  it('(c) odznaczenie pola ukrywa elementy, zaznaczenie przywraca', () => {
    const { container } = renderChart('gold', null);
    const svg = container.querySelector('.price-chart-svg svg');
    const toggleInput = (labelText) => {
      const label = [...container.querySelectorAll('label')].find((l) => l.textContent.trim() === labelText);
      return label.querySelector('input[type="checkbox"]');
    };

    expect(svg.querySelector('path[stroke="#8b5cf6"]')).toBeTruthy();
    fireEvent.click(toggleInput('SMA 50'));
    expect(svg.querySelector('path[stroke="#8b5cf6"]')).toBeNull();
    fireEvent.click(toggleInput('SMA 50'));
    expect(svg.querySelector('path[stroke="#8b5cf6"]')).toBeTruthy();

    expect(svg.querySelector('path[stroke="#f43f5e"]')).toBeTruthy();
    fireEvent.click(toggleInput('SMA 200'));
    expect(svg.querySelector('path[stroke="#f43f5e"]')).toBeNull();
    fireEvent.click(toggleInput('SMA 200'));
    expect(svg.querySelector('path[stroke="#f43f5e"]')).toBeTruthy();

    expect([...svg.querySelectorAll('text')].some((t) => t.textContent === '▼')).toBe(true);
    fireEvent.click(toggleInput('Krzyże'));
    expect([...svg.querySelectorAll('text')].some((t) => t.textContent === '▼')).toBe(false);
    fireEvent.click(toggleInput('Krzyże'));
    expect([...svg.querySelectorAll('text')].some((t) => t.textContent === '▼')).toBe(true);

    // Pivot (tydzień): inline wykres z pivots_weekly — etykiety PP obecne, po odznaczeniu znikają.
    const pivotChart = {
      ...baseChart,
      candles: [
        ...baseCandles.slice(0, 5),
        ...baseCandles.slice(5).map((c) => ({ ...c, o: 200, h: 202, l: 198, c: 200 })),
      ],
      last_bar_date: '2026-01-16',
      pivots_weekly: [
        { od: '2026-01-05', do: '2026-01-09', PP: 100, R1: 110, R2: 120, R3: 130, S1: 90, S2: 80, S3: 70 },
        { od: '2026-01-12', do: '2026-01-16', PP: 200, R1: 210, R2: 220, R3: 230, S1: 190, S2: 180, S3: 170 },
      ],
    };
    const { container: cPivot } = renderInline(pivotChart, null);
    const svgPivot = cPivot.querySelector('.price-chart-svg svg');
    const togglePivot = (labelText) => {
      const label = [...cPivot.querySelectorAll('label')].find((l) => l.textContent.trim() === labelText);
      return label.querySelector('input[type="checkbox"]');
    };
    expect(svgPivot.innerHTML).toContain('PP ');
    fireEvent.click(togglePivot('Pivot (tydzień)'));
    expect(svgPivot.innerHTML).not.toContain('PP ');
    fireEvent.click(togglePivot('Pivot (tydzień)'));
    expect(svgPivot.innerHTML).toContain('PP ');
  });

  it('(d) odcinki pivotów dwóch kolejnych tygodni mają różne poziomy i nie przekraczają granicy tygodnia', () => {
    const candles = [];
    for (let i = 0; i < 5; i++) candles.push({ time: `2026-01-${String(5 + i).padStart(2, '0')}`, o: 100, h: 102, l: 98, c: 100 });
    for (let i = 0; i < 5; i++) candles.push({ time: `2026-01-${String(12 + i).padStart(2, '0')}`, o: 200, h: 202, l: 198, c: 200 });
    const chart = {
      ...baseChart, candles, last_bar_date: '2026-01-16',
      pivots_weekly: [
        { od: '2026-01-05', do: '2026-01-09', PP: 100, R1: 110, R2: 120, R3: 130, S1: 90, S2: 80, S3: 70 },
        { od: '2026-01-12', do: '2026-01-16', PP: 200, R1: 210, R2: 220, R3: 230, S1: 190, S2: 180, S3: 170 },
      ],
    };
    const { container } = renderInline(chart, null);
    const svg = container.querySelector('.price-chart-svg svg');
    const purple = [...svg.querySelectorAll('line')].filter((l) => l.getAttribute('stroke') === '#a855f7');
    expect(purple.length).toBeGreaterThanOrEqual(2);
    const ys = new Set(purple.map((l) => l.getAttribute('y1')));
    expect(ys.size).toBeGreaterThanOrEqual(2);
    const plotW = 700 - 55 - 165;
    purple.forEach((l) => {
      expect(Math.abs(parseFloat(l.getAttribute('x2')) - parseFloat(l.getAttribute('x1')))).toBeLessThan(plotW);
    });
  });

  it('(e) etykiety osi dat mają odstęp >= 80 px i nie nachodzą na siebie', () => {
    const candles = [];
    for (let i = 0; i < 200; i++) {
      candles.push({ time: `2026-${String(1 + Math.floor(i / 20)).padStart(2, '0')}-${String((i % 20) + 1).padStart(2, '0')}`, o: 100, h: 102, l: 98, c: 100 });
    }
    const chart = { ...baseChart, candles, last_bar_date: candles[candles.length - 1].time };
    const { container } = renderInline(chart, null);
    const svg = container.querySelector('.price-chart-svg svg');
    const xs = [...svg.querySelectorAll('text')]
      .map((t) => ({ x: parseFloat(t.getAttribute('x')), text: t.textContent }))
      .filter((t) => /^\d{4}-\d{2}-\d{2}$/.test(t.text))
      .sort((a, b) => a.x - b.x);
    expect(xs.length).toBeGreaterThan(1);
    for (let i = 1; i < xs.length; i++) {
      expect(xs[i].x - xs[i - 1].x).toBeGreaterThanOrEqual(80 - 1e-6);
    }
  });
});
