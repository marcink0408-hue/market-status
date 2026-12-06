import { test, expect } from 'vitest';
import {
  hasReadyUnsubmitted,
  pendingInstrument,
  welcomeSummary,
} from '../src/utils/welcome.js';

const emptySubmitted = {};

test('hasReadyUnsubmitted: nieozłożony sygnał READY -> pomijamy powitanie', () => {
  const instruments = [
    { symbol: 'us500', status: 'READY', signal: { signal_bar_date: '2026-12-04T00:00:00' } },
    { symbol: 'eurusd', status: 'NO_SETUP' },
  ];
  expect(hasReadyUnsubmitted(instruments, emptySubmitted)).toBe(true);
});

test('hasReadyUnsubmitted: sygnał już złożony -> nie pomijamy powitania', () => {
  const instruments = [
    { symbol: 'us500', status: 'READY', signal: { signal_bar_date: '2026-12-04T00:00:00' } },
  ];
  expect(hasReadyUnsubmitted(instruments, { 'us500+2026-12-04T00:00:00': true })).toBe(false);
  expect(hasReadyUnsubmitted([{ symbol: 'eurusd', status: 'NO_SETUP' }], emptySubmitted)).toBe(false);
  expect(hasReadyUnsubmitted([], emptySubmitted)).toBe(false);
});

test('pendingInstrument zwraca pierwszy nieozłożony sygnał READY', () => {
  const instruments = [
    { symbol: 'eurusd', status: 'NO_SETUP' },
    { symbol: 'us500', status: 'READY', signal: { signal_bar_date: '2026-12-04T00:00:00' } },
  ];
  const pi = pendingInstrument(instruments, emptySubmitted);
  expect(pi.symbol).toBe('us500');
  expect(pendingInstrument(instruments, { 'us500+2026-12-04T00:00:00': true })).toBeUndefined();
});

test('welcomeSummary: brak okazji z datą', () => {
  expect(
    welcomeSummary([{ symbol: 'eurusd', status: 'NO_SETUP' }], '2026-12-04'),
  ).toBe('Dane z 2026-12-04. Brak okazji dziś');
});

test('welcomeSummary: obserwowane instrumenty WATCH', () => {
  const instruments = [
    { symbol: 'uk100', status: 'WATCH' },
    { symbol: 'eurusd', status: 'NO_SETUP' },
  ];
  expect(
    welcomeSummary(instruments, '2026-12-04'),
  ).toBe('Dane z 2026-12-04. Obserwowane: UK100');
});

test('welcomeSummary: bez daty i bez okazji', () => {
  expect(welcomeSummary([{ symbol: 'gold', status: 'NO_SETUP' }], null)).toBe('Brak okazji dziś');
});

test('welcomeSummary zwraca null gdy jest gotowy sygnał READY', () => {
  expect(
    welcomeSummary([{ symbol: 'us500', status: 'READY', signal: { signal_bar_date: 'x' } }], '2026-12-04'),
  ).toBe(null);
});
