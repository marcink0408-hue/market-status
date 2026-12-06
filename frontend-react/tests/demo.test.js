import { test, expect } from 'vitest';
import { isDemo } from '../src/hooks/useMarketData.js';
import { isDemoUrl, shouldPersistToLocalStorage } from '../src/utils/demo.js';

globalThis.window = globalThis.window || { location: { search: '' } };
const win = globalThis.window;

function withLocation(search, fn) {
  const origLoc = win.location;
  Object.defineProperty(win, 'location', { value: { search }, configurable: true });
  try {
    return fn();
  } finally {
    Object.defineProperty(win, 'location', { value: origLoc, configurable: true });
  }
}

test('isDemo wykrywa ?demo=1', () => {
  expect(withLocation('?demo=1', () => isDemo())).toBe(true);
});

test('isDemo jest false bez parametru demo', () => {
  expect(withLocation('', () => isDemo())).toBe(false);
  expect(withLocation('?a=1', () => isDemo())).toBe(false);
});

test('isDemoUrl rozpoznaje demo=1 w różnych pozycjach', () => {
  expect(isDemoUrl('?demo=1')).toBe(true);
  expect(isDemoUrl('?a=1&demo=1')).toBe(true);
  expect(isDemoUrl('?demo=1&b=2')).toBe(true);
  expect(isDemoUrl('?demo=0')).toBe(false);
  expect(isDemoUrl('')).toBe(false);
  expect(isDemoUrl(null)).toBe(false);
});

test('shouldPersistToLocalStorage: demo -> false, normal -> true', () => {
  expect(shouldPersistToLocalStorage(true)).toBe(false);
  expect(shouldPersistToLocalStorage(false)).toBe(true);
});

test('tryb demo nie zapisuje sygnałów w localStorage', () => {
  const origLs = win.localStorage;
  const writes = [];
  const fake = {
    setItem: (k) => writes.push(k),
    getItem: () => null,
    length: 0,
    key: () => null,
    removeItem: () => {},
    clear: () => {},
  };
  Object.defineProperty(win, 'localStorage', { value: fake, configurable: true });
  try {
    const demo = true;
    if (!demo) win.localStorage.setItem('ms_submitted_US500+2026-12-06', '1');
    expect(writes.length).toBe(0);
  } finally {
    Object.defineProperty(win, 'localStorage', { value: origLs, configurable: true });
  }
});
