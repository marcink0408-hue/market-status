import { test } from 'node:test';
import assert from 'node:assert/strict';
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
  assert.equal(hasReadyUnsubmitted(instruments, emptySubmitted), true);
});

test('hasReadyUnsubmitted: sygnał już złożony -> nie pomijamy powitania', () => {
  const instruments = [
    { symbol: 'us500', status: 'READY', signal: { signal_bar_date: '2026-12-04T00:00:00' } },
  ];
  assert.equal(hasReadyUnsubmitted(instruments, { 'us500+2026-12-04T00:00:00': true }), false);
  assert.equal(hasReadyUnsubmitted([{ symbol: 'eurusd', status: 'NO_SETUP' }], emptySubmitted), false);
  assert.equal(hasReadyUnsubmitted([], emptySubmitted), false);
});

test('pendingInstrument zwraca pierwszy nieozłożony sygnał READY', () => {
  const instruments = [
    { symbol: 'eurusd', status: 'NO_SETUP' },
    { symbol: 'us500', status: 'READY', signal: { signal_bar_date: '2026-12-04T00:00:00' } },
  ];
  const pi = pendingInstrument(instruments, emptySubmitted);
  assert.equal(pi.symbol, 'us500');
  assert.equal(pendingInstrument(instruments, { 'us500+2026-12-04T00:00:00': true }), undefined);
});

test('welcomeSummary: brak okazji z datą', () => {
  assert.equal(
    welcomeSummary([{ symbol: 'eurusd', status: 'NO_SETUP' }], '2026-12-04'),
    'Dane z 2026-12-04. Brak okazji dziś',
  );
});

test('welcomeSummary: obserwowane instrumenty WATCH', () => {
  const instruments = [
    { symbol: 'uk100', status: 'WATCH' },
    { symbol: 'eurusd', status: 'NO_SETUP' },
  ];
  assert.equal(
    welcomeSummary(instruments, '2026-12-04'),
    'Dane z 2026-12-04. Obserwowane: UK100',
  );
});

test('welcomeSummary: bez daty i bez okazji', () => {
  assert.equal(welcomeSummary([{ symbol: 'gold', status: 'NO_SETUP' }], null), 'Brak okazji dziś');
});

test('welcomeSummary zwraca null gdy jest gotowy sygnał READY', () => {
  assert.equal(
    welcomeSummary([{ symbol: 'us500', status: 'READY', signal: { signal_bar_date: 'x' } }], '2026-12-04'),
    null,
  );
});
