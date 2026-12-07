import { test, expect } from 'vitest';
import {
  formatPrice,
  formatPLN,
  formatPct,
  formatLots,
  roundDecimals,
  isRecentBar,
} from '../src/utils/format.js';

test('formatPrice zaokrągla według symbolu i kontekstu (pl-PL)', () => {
  // indeksy i gold: 0 miejsc
  expect(formatPrice('us500', 5490.123456, 'card')).toBe('5490');
  expect(formatPrice('uk100', 8210.9, 'card')).toBe('8211');
  expect(formatPrice('gold', 2650.4, 'card')).toBe('2650');
  // eurusd: 4 miejsca wszędzie
  expect(formatPrice('eurusd', 1.08523, 'order')).toBe('1,0852');
  expect(formatPrice('eurusd', 1.08523, 'chart')).toBe('1,0852');
  // usdjpy: watch/card 0, order/chart 2
  expect(formatPrice('usdjpy', 161.46, 'watch')).toBe('161');
  expect(formatPrice('usdjpy', 161.46, 'order')).toBe('161,46');
  expect(formatPrice('usdjpy', 161.46, 'chart')).toBe('161,46');
  expect(formatPrice(null, null)).toBe('—');
  expect(formatPrice('eurusd', NaN)).toBe('—');
});

test('formatPLN formatuje walutę', () => {
  expect(formatPLN(103.4675)).toContain('103,47');
  expect(formatPLN(0)).toContain('0,00');
  expect(formatPLN(null)).toBe('—');
});

test('formatPct dodaje znak %', () => {
  expect(formatPct(1.0347, 2)).toBe('1,03 %');
  expect(formatPct(null)).toBe('—');
});

test('formatLots 3 miejsca dziesiętne', () => {
  expect(formatLots(0.05)).toBe('0,050');
  expect(formatLots(0)).toBe('0,000');
  expect(formatLots(null)).toBe('—');
});

test('roundDecimals', () => {
  expect(roundDecimals(49.47, 2)).toBe(49.47);
  expect(roundDecimals(1.0049, 2)).toBe(1.0);
  expect(roundDecimals(null, 2)).toBe(null);
});

test('isRecentBar: ostatnia sprzedaj 4 dni to false, starsza to true', () => {
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  const fourDaysAgo = new Date(today);
  fourDaysAgo.setUTCDate(today.getUTCDate() - 4);
  const fiveDaysAgo = new Date(today);
  fiveDaysAgo.setUTCDate(today.getUTCDate() - 5);
  expect(isRecentBar(fourDaysAgo.toISOString())).toBe(false);
  expect(isRecentBar(fiveDaysAgo.toISOString())).toBe(true);
  expect(isRecentBar('')).toBe(false);
});
