import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'node:path';
import React from 'react';
import App from '../src/App.jsx';
import { formatPrice } from '../src/utils/format.js';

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

function xtbFor(symbol) {
  return instrumentsBySymbol[symbol]?.xtb_symbol || symbol.toUpperCase();
}
function chartJson(symbol) {
  return JSON.parse(
    fs.readFileSync(path.join(OUTPUT, 'chart', \`\${xtbFor(symbol)}.json\`), 'utf-8'),
  );
}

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

describe('formatPrice w caym DOM (App z zamockowanym fetch)', () => {
  beforeEach(() => {
    mockFetch();
  });
  afterEach(() => {
    globalThis.fetch = undefined;
    vi.unstubAllGlobals();
  });

  it('adna liczba dla instrumentów ≠ eurusd nie ma >2 miejsc po przecinku; eurusd nie ma >4', async () => {
    render(React.createElement(App));
    await act(async () => {
      await new Promise((r) => setTimeout(r, 2500));
    });
    await waitFor(() =>
      expect(
        screen.getByText(\`Wykres — \${defaultName} (D1)\`),
      ).toBeInTheDocument(),
    );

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

    const eurusd = instrumentsBySymbol['eurusd'];
    if (eurusd) {
      const exp = formatPrice('eurusd', eurusd.price);
      expect(text).toContain(exp);
    }
  });

  it('panel zlecenia dla READY pokazuje ceny z 2 miejscami (non-eurusd)', async () => {
    render(React.createElement(App));
    await act(async () => {
      await new Promise((r) => setTimeout(r, 2500));
    });
    await waitFor(() =>
      expect(
        screen.getByText(\`Wykres — \${defaultName} (D1)\`),
      ).toBeInTheDocument(),
    );

    const btns = screen.getAllByRole('button', { name: /Poka zlecenie/ });
    expect(btns.length).toBeGreaterThan(0);
    fireEvent.click(btns[0]);
    await waitFor(() =>
      expect(screen.getByText(/Panel zlecenia/)).toBeInTheDocument(),
    );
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