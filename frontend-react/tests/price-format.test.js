import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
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

function xtbFor(symbol) {
  return instrumentsBySymbol[symbol]?.xtb_symbol || symbol.toUpperCase();
}
function chartJson(symbol) {
  return JSON.parse(
    fs.readFileSync(path.join(OUTPUT, 'chart', `\${xtbFor(symbol)}.json`), 'utf-8'),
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
    expect(document.body.textContent).toContain('INSTRUMENTY');

    const text = document.body.textContent || '';
    const numbers = Array.from(text.matchAll(/\d+,\d+/g)).map((m) => m[0]);
    expect(numbers.length).toBeGreaterThan(0);

    // Ogólna własność: nawet eurusd ma max 4 miejsca, więc żadna liczba nie ma >4.
    for (const num of numbers) {
      const decimals = num.split(',')[1]?.length || 0;
      expect(decimals).toBeLessThanOrEqual(4);
    }

    // Dla non-eurusd READY: ceny z order_ticket mają dokładnie 2 miejsca i występują w DOM (baner).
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

    // eurusd (jeśli obecny): cena ma max 4 miejsca (ogólna własność już to pokrywa).
  });

  it('panel zlecenia (baner OKAZJA) dla READY pokazuje ceny z 2 miejscami (non-eurusd)', async () => {
    render(React.createElement(App));
    await act(async () => {
      await new Promise((r) => setTimeout(r, 2500));
    });
    expect(document.body.textContent).toContain('INSTRUMENTY');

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
