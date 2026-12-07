import { test, expect } from 'vitest';
import {
  formatPrice,
  formatPLN,
  formatPct,
  formatLots,
  roundDecimals,
  isRecentBar,
} from '../src/utils/format.js';

test('formatPrice zaokrągla według symbolu (reguła punktu 1: 2 miejsca, eurusd 4)', () => {
  // us500, uk100, gold, usdjpy: dokładnie 2 miejsca po przecinku
  expect(formatPrice('us500', 5490.123456)).toBe('5490,12');
  expect(formatPrice('uk100', 8210.9)).toBe('8210,90');
  expect(formatPrice('gold', 2650.4)).toBe('2650,40');
  expect(formatPrice('usdjpy', 161.46)).toBe('161,46');
  // eurusd: 4 miejsca po przecinku
  expect(formatPrice('eurusd', 1.08523)).toBe('1,0852');
  expect(formatPrice('eurusd', 1.08523456)).toBe('1,0852');
  // brak separatora tysięcy
  expect(formatPrice('us500', 7188.427473)).toBe('7188,43');
  // null / NaN -> kreska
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
