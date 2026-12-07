import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'node:path';
import React from 'react';
import App from '../src/App.jsx';

const OUTPUT = path.join(process.cwd(), '..', 'output');
const STATE_PATH = path.join(OUTPUT, 'state.json');
const state = JSON.parse(fs.readFileSync(STATE_PATH, 'utf-8'));

const instrumentsBySymbol = Object.fromEntries(
  state.instruments.map((i) => [i.symbol, i]),
);

const DISPLAY_NAME = {
  us500: 'US500',
  uk100: 'UK100',
  eurusd: 'EUR/USD',
  usdjpy: 'USD/JPY',
  gold: 'GOLD',
};

function xtbFor(symbol) {
  return instrumentsBySymbol[symbol]?.xtb_symbol || symbol.toUpperCase();
}
function chartJson(symbol) {
  return JSON.parse(
    fs.readFileSync(path.join(OUTPUT, 'chart', \`\${xtbFor(symbol)}.json\`), 'utf-8'),
  );
}

// Domylny wykres = pierwszy READY (KANDYDAT przed OBSERWACJA, gold na kocu),
// tak samo jak w App.jsx.
const defaultReady = (() => {
  const ready = state.instruments.filter((i) => i.status === 'READY');
  if (ready.length === 0) return null;
  const rank = (i) => {
    if (i.symbol === 'gold') return 100;
    const e = i.signal?.evidence_status;
    return e === 'KANDYDAT' ? 0 : e === 'OBSERWACJA' ? 1 : 2;
  };
  return [...ready].sort((a, b) => rank(a) - rank(b))[0].symbol;
})();
const defaultName = defaultReady ? DISPLAY_NAME[defaultReady] : null;

function mockFetch() {
  const mockFetch = vi.fn(async (url) => {
    const u = String(url);
    if (u.includes('/state.json')) {
      return { ok: true, status: 200, json: async () => state };
    }
    const m = u.match(/\/chart\/([A-Z0-9]+)\.json/);
    if (m) {
      const instr = state.instruments.find((i) => i.xtb_symbol === m[1]);
      if (!instr) {
        return { ok: false, status: 404, json: async () => ({}) };
      }
      return { ok: true, status: 200, json: async () => chartJson(instr.symbol) };
    }
    return { ok: false, status: 404, json: async () => ({}) };
  });
  globalThis.fetch = mockFetch;
  return mockFetch;
}

describe('App wykres (dane wygenerowane lokalnie)', () => {
  beforeEach(() => {
    mockFetch();
  });
  afterEach(() => {
    globalThis.fetch = undefined;
    vi.unstubAllGlobals();
  });

  it('po wyborze kadego instrumentu pokazuje wykres z ≥50 elementami wiec i 3 liniami poziomów dla READY', async () => {
    render(React.createElement(App));
    await act(async () => {
      await new Promise((r) => setTimeout(r, 1200));
    });
    await waitFor(() =>
      expect(
        screen.getByText(new RegExp(\`Wykres — \${defaultName} \\\\(D1\\\\)`)),
      ).toBeInTheDocument(),
    );

    const symbols = ['us500', 'uk100', 'eurusd', 'usdjpy', 'gold'];
    for (const symbol of symbols) {
      const tile = document.querySelector(\`[data-instrument="\${symbol}"]\`);
      expect(tile, \`brak kafelka \${symbol}\`).toBeTruthy();
      fireEvent.click(tile);

      const name = DISPLAY_NAME[symbol];
      await waitFor(() =>
        expect(
          screen.getByText(new RegExp(\`Wykres — \${name} \\\\(D1\\\\)`)),
        ).toBeInTheDocument(),
      );

      await waitFor(() => {
        const svg = document.querySelector('.price-chart-svg svg');
        expect(svg, \`brak SVG dla \${symbol}\`).toBeTruthy();
        const candles = svg.querySelectorAll('line, rect');
        expect(candles.length).toBeGreaterThanOrEqual(50);
      });

      const svg = document.querySelector('.price-chart-svg svg');
      const levels = svg.querySelectorAll('line[stroke-dasharray="6,4"]');
      const isReady = instrumentsBySymbol[symbol].status === 'READY';
      if (isReady) {
        expect(levels.length).toBe(3);
        expect(svg.innerHTML).toContain('Wejcie');
        expect(svg.innerHTML).toContain('SL');
        expect(svg.innerHTML).toContain('TP');
      } else {
        expect(levels.length).toBe(0);
      }
    }
  });

  describe('interakcja wykresu (zoom kókiem, pan, reset)', () => {
    it('wheel zmienia liczb widocznych wiec, reset przywraca widok domylny', async () => {
      render(React.createElement(App));
      await act(async () => {
        await new Promise((r) => setTimeout(r, 1200));
      });
      await waitFor(() =>
        expect(
          screen.getByText(new RegExp(\`Wykres — \${defaultName} \\\\(D1\\\\)`)),
        ).toBeInTheDocument(),
      );

      const svg = document.querySelector('.price-chart-svg svg');
      expect(svg).toBeTruthy();
      // jsdom zwraca same zera z getBoundingClientRect — ustawiamy bezpieczny fallback.
      svg.getBoundingClientRect = () => ({
        left: 0,
        top: 0,
        width: 700,
        height: 360,
      });
      const container = document.querySelector('.svg-container');
      if (container) {
        container.getBoundingClientRect = () => ({
          left: 0,
          top: 0,
          width: 700,
          height: 360,
        });
      }

      const countBefore = svg.querySelectorAll('line, rect').length;

      // zoom in (deltaY < 0) → mniej widocznych wiec.
      await act(async () => {
        fireEvent.wheel(svg, {
          deltaY: -100,
          clientX: 350,
          bubbles: true,
        });
      });
      const countAfterZoom = svg.querySelectorAll('line, rect').length;
      expect(countAfterZoom).not.toBe(countBefore);

      // przycisk reset jest aktywny (widok nie jest domylny po zoomie).
      const resetBtn = document.querySelector(
        'button[aria-label="Resetuj widok do ostatnich 120 wiec"]',
      );
      expect(resetBtn).toBeTruthy();
      expect(resetBtn.disabled).toBe(false);

      // reset przywraca widok domylny.
      await act(async () => {
        fireEvent.click(resetBtn);
      });
      expect(resetBtn.disabled).toBe(true);
    });

    it('przeciganie zmienia widok (pierwsz widoczn dat)', async () => {
      render(React.createElement(App));
      await act(async () => {
        await new Promise((r) => setTimeout(r, 1200));
      });
      await waitFor(() =>
        expect(
          screen.getByText(new RegExp(\`Wykres — \${defaultName} \\\\(D1\\\\)`)),
        ).toBeInTheDocument(),
      );

      const svg = document.querySelector('.price-chart-svg svg');
      svg.getBoundingClientRect = () => ({
        left: 0,
        top: 0,
        width: 700,
        height: 360,
      });

      const innerBefore = svg.innerHTML;

      // przeciganie mysz w prawo (pointer events).
      const down = new PointerEvent('pointerdown', {
        button: 0,
        clientX: 100,
        bubbles: true,
      });
      svg.dispatchEvent(down);
      const move = new PointerEvent('pointermove', {
        button: 0,
        clientX: 260,
        bubbles: true,
      });
      svg.dispatchEvent(move);
      const up = new PointerEvent('pointerup', { button: 0, bubbles: true });
      svg.dispatchEvent(up);

      await act(async () => {});
      const innerAfter = svg.innerHTML;
      expect(innerAfter).not.toBe(innerBefore);
    });
  });
});