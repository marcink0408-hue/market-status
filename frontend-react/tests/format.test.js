import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  formatPrice,
  formatPLN,
  formatPct,
  formatLots,
  roundDecimals,
  isRecentBar,
} from '../src/utils/format.js';

test('formatPrice zaokrągla do podanej liczby miejsc (pl-PL)', () => {
  assert.equal(formatPrice(5490.123456, 2), '5490,12');
  assert.equal(formatPrice(1.08523, 5), '1,08523');
  assert.equal(formatPrice(5490, 2), '5490,00');
  assert.equal(formatPrice(null), '—');
  assert.equal(formatPrice(NaN), '—');
});

test('formatPLN formatuje walutę', () => {
  assert.ok(formatPLN(103.4675).includes('103,47'));
  assert.ok(formatPLN(0).includes('0,00'));
  assert.equal(formatPLN(null), '—');
});

test('formatPct dodaje znak %', () => {
  assert.equal(formatPct(1.0347, 2), '1,03 %');
  assert.equal(formatPct(null), '—');
});

test('formatLots 3 miejsca dziesiętne', () => {
  assert.equal(formatLots(0.05), '0,050');
  assert.equal(formatLots(0), '0,000');
  assert.equal(formatLots(null), '—');
});

test('roundDecimals', () => {
  assert.equal(roundDecimals(49.47, 2), 49.47);
  assert.equal(roundDecimals(1.0049, 2), 1.0);
  assert.equal(roundDecimals(null, 2), null);
});

test('isRecentBar: ostatnia sprzedaj 4 dni to false, starsza to true', () => {
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  const fourDaysAgo = new Date(today);
  fourDaysAgo.setUTCDate(today.getUTCDate() - 4);
  const fiveDaysAgo = new Date(today);
  fiveDaysAgo.setUTCDate(today.getUTCDate() - 5);
  assert.equal(isRecentBar(fourDaysAgo.toISOString()), false);
  assert.equal(isRecentBar(fiveDaysAgo.toISOString()), true);
  assert.equal(isRecentBar(''), false);
});
