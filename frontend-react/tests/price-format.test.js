import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, act } from '@testing-library/react';
import React from 'react';
import App from '../src/App.jsx';
import { formatPrice } from '../src/utils/format.js';

const state = {
  schema_version: '1.0.0',
  engine_version: '3.0.0-clean',
  run_id: 'test-run',
  generated_at: '2026-01-15T00:00:00Z',
  run_status: 'FULL_SUCCESS',
  data_status: 'CURRENT',
  instruments: [
    {
      symbol: 'us500', xtb_symbol: 'US500', group: 'INDEKSY',
      price: 5000.50, atr: 25.0, atr_pct: 0.5, regime: 'UP',
      status: 'READY', data_reliable: true,
      signal: { entry: 5000.00, stop_loss: 4950.00, take_profit: 5100.00, rr: 2.0, direction: 'LONG' },
      order_ticket: { entry: 5000.00, sl: 4950.00, tp: 5100.00 },
      strategies: [{ strategy_id: 'ichi_supertrend', is_ready: true, conformity_pct: 100, direction: 'LONG' }],
    },
    {
      symbol: 'uk100', xtb_symbol: 'UK100', group: 'INDEKSY',
      price: 7500.25, atr: 20.0, atr_pct: 0.3, regime: 'UP',
      status: 'READY', data_reliable: true,
      signal: { entry: 7500.00, stop_loss: 7480.00, take_profit: 7540.00, rr: 2.0, direction: 'LONG' },
      order_ticket: { entry: 7500.00, sl: 7480.00, tp: 7540.00 },
      strategies: [{ strategy_id: 'ichi_supertrend', is_ready: true, conformity_pct: 100, direction: 'LONG' }],
    },
    {
      symbol: 'eurusd', xtb_symbol: 'EURUSD', group: 'USD',
      price: 1.0850, atr: 0.0050, atr_pct: 0.46, regime: 'UP',
      status: 'READY', data_reliable: true,
      signal: { entry: 1.0850, stop_loss: 1.0800, take_profit: 1.0950, rr: 2.0, direction: 'LONG' },
      order_ticket: { entry: 1.0850, sl: 1.0800, tp: 1.0950 },
      strategies: [{ strategy_id: 'ichi_supertrend', is_ready: true, conformity_pct: 100, direction: 'LONG' }],
    },
    {
      symbol: 'usdjpy', xtb_symbol: 'USDJPY', group: 'USD',
      price: 145.50, atr: 0.8, atr_pct: 0.55, regime: 'DOWN',
      status: 'WATCH', data_reliable: true,
      signal: null, strategies: [{ strategy_id: 'ichi_supertrend', is_ready: false, conformity_pct: 75, direction: 'SHORT' }],
    },
    {
      symbol: 'gold', xtb_symbol: 'GOLD', group: 'USD',
      price: 2650.00, atr: 15.0, atr_pct: 0.57, regime: 'UP',
      status: 'READY', data_reliable: true,
      signal: { entry: 2650.00, stop_loss: 2635.00, take_profit: 2680.00, rr: 2.0, direction: 'LONG' },
      order_ticket: { entry: 2650.00, sl: 2635.00, tp: 2680.00 },
      strategies: [{ strategy_id: 'ichi_supertrend', is_ready: true, conformity_pct: 100, direction: 'LONG' }],
    },
  ],
  active_signals: [],
  candidates: [],
  events: [],
  lifecycle_statuses: {},
  diagnostics: {},
  warnings: [],
  data_freshness: {},
  last_bar_date: '2026-01-14',
  research: [],
};

const instrumentsBySymbol = Object.fromEntries(
  state.instruments.map((i) => [i.symbol, i]),
);

function xtbFor(symbol) {
  return instrumentsBySymbol[symbol]?.xtb_symbol || symbol.toUpperCase();
}

function mockFetch() {
  const mockFetch = vi.fn(async (url) => {
    const u = String(url);
    if (u.includes('/state.json')) {
      return { ok: true, status: 200, json: async () => state };
    }
    return { ok: false, status: 404, json: async () => ({}) };
  });
  globalThis.fetch = mockFetch;
  return mockFetch;
}

describe('formatPrice w całym DOM (App z zamockowanym fetch)', () => {
  beforeEach(() => {
    mockFetch();
  });
  afterEach(() => {
    globalThis.fetch = undefined;
    vi.unstubAllGlobals();
  });

  it('żadna liczba w DOM nie ma >4 miejsca po przecinku; ceny non-eurusd READY mają 2 miejsca', async () => {
    render(React.createElement(App));
    await act(async () => {
      await new Promise((r) => setTimeout(r, 2500));
    });
    expect(document.body.textContent).toContain('Instrumenty');

    const text = document.body.textContent || '';
    const numbers = Array.from(text.matchAll(/\d+,\d+/g)).map((m) => m[0]);
    expect(numbers.length).toBeGreaterThan(0);

    for (const num of numbers) {
      const decimals = num.split(',')[1]?.length || 0;
      expect(decimals).toBeLessThanOrEqual(4);
    }

    const ready = state.instruments.filter((i) => i.status === 'READY');
    for (const instr of ready) {
      const sym = instr.symbol;
      const ticket = instr.order_ticket;
      if (!ticket) continue;
      const expected = [ticket.entry, ticket.sl, ticket.tp].map((v) =>
        formatPrice(sym, v),
      );
      for (const exp of expected) {
        expect(text).toContain(exp);
      }
      const symDecimals = sym === 'eurusd' ? 4 : 2;
      for (const v of [ticket.entry, ticket.sl, ticket.tp]) {
        const full = String(v).replace('.', ',');
        const fullDecimals = full.split(',')[1]?.length || 0;
        if (fullDecimals > symDecimals) {
          expect(text).not.toContain(full);
        }
      }
    }
  });

  it('panel zlecenia (baner OKAZJA) dla READY pokazuje ceny z 2 miejscami (non-eurusd)', async () => {
    render(React.createElement(App));
    await act(async () => {
      await new Promise((r) => setTimeout(r, 2500));
    });
    expect(document.body.textContent).toContain('Instrumenty');

    const text = document.body.textContent || '';
    const firstReady = state.instruments.find((i) => i.status === 'READY');
    expect(firstReady).toBeTruthy();
    const ticket = firstReady.order_ticket;
    expect(ticket).toBeTruthy();
    expect(text).toContain(formatPrice(firstReady.symbol, ticket.entry));
    expect(text).toContain(formatPrice(firstReady.symbol, ticket.sl));
    expect(text).toContain(formatPrice(firstReady.symbol, ticket.tp));
  });
});