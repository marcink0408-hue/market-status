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

  it('po wyborze każdego instrumentu pokazuje wykres z ≥50 elementami świec i 3 liniami poziomów dla READY', async () => {
    render(React.createElement(App));
    // Poczekaj na rozstrzygnięcie zamockowanego fetch i wyrenderowanie danych.
    await act(async () => {
      await new Promise((r) => setTimeout(r, 500));
    });
    await waitFor(() =>
      expect(screen.getByText(/Wykres — US500 \(D1\)/)).toBeInTheDocument(),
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
        expect(screen.getByText(/Wejście/)).toBeInTheDocument();
        expect(screen.getByText(/SL/)).toBeInTheDocument();
        expect(screen.getByText(/TP/)).toBeInTheDocument();
      } else {
        expect(levels.length).toBe(0);
      }
    }
  });
});
