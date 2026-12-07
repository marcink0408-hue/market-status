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
    fs.readFileSync(path.join(OUTPUT, 'chart', `${xtbFor(symbol)}.json`), 'utf-8'),
  );
}

describe('App wykres (dane wygenerowane lokalnie)', () => {
  beforeEach(() => {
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
  });

  afterEach(() => {
    globalThis.fetch = undefined;
    vi.unstubAllGlobals();
  });

  const symbols = ['us500', 'uk100', 'eurusd', 'usdjpy', 'gold'];

  // Domyślny wykres = pierwszy READY (KANDYDAT przed OBSERWACJA, gold na końcu),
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

  it('po wyborze każdego instrumentu pokazuje wykres z ≥50 elementami świec i 3 liniami poziomów dla READY', async () => {
    render(React.createElement(App));
    // Poczekaj na rozstrzygnięcie zamockowanego fetch i wyrenderowanie danych.
    await act(async () => {
      await new Promise((r) => setTimeout(r, 1200));
    });
    await waitFor(() =>
      expect(screen.getByText(new RegExp(`Wykres — ${defaultName} \\(D1\\)`))).toBeInTheDocument(),
    );

    for (const symbol of symbols) {
      const tile = document.querySelector(`[data-instrument="${symbol}"]`);
      expect(tile, `brak kafelka ${symbol}`).toBeTruthy();
      fireEvent.click(tile);

      const name = DISPLAY_NAME[symbol];
      await waitFor(() =>
        expect(screen.getByText(new RegExp(`Wykres — ${name} \\(D1\\)`))).toBeInTheDocument(),
      );

      await waitFor(() => {
        const svg = document.querySelector('.price-chart-svg svg');
        expect(svg, `brak SVG dla ${symbol}`).toBeTruthy();
        const candles = svg.querySelectorAll('line, rect');
        expect(candles.length).toBeGreaterThanOrEqual(50);
      });

      const svg = document.querySelector('.price-chart-svg svg');
      const levels = svg.querySelectorAll('line[stroke-dasharray="6,4"]');
      const isReady = instrumentsBySymbol[symbol].status === 'READY';
      if (isReady) {
        expect(levels.length).toBe(3);
        // eslint-disable-next-line no-console

        // eslint-disable-next-line no-console
        console.log('DIAG3 svg texts:', svg ? [...svg.querySelectorAll('text')].map(t => t.textContent) : null);
        expect(screen.getByText(/Wejście/)).toBeInTheDocument();
        // eslint-disable-next-line no-console
        expect(svg.innerHTML).toContain('SL');
        expect(svg.innerHTML).toContain('TP');
      } else {
        expect(levels.length).toBe(0);
      }
    }
  });
});
