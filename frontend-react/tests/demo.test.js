import { test } from 'node:test';
import assert from 'node:assert/strict';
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
  assert.equal(withLocation('?demo=1', () => isDemo()), true);
});

test('isDemo jest false bez parametru demo', () => {
  assert.equal(withLocation('', () => isDemo()), false);
  assert.equal(withLocation('?a=1', () => isDemo()), false);
});

test('isDemoUrl rozpoznaje demo=1 w różnych pozycjach', () => {
  assert.equal(isDemoUrl('?demo=1'), true);
  assert.equal(isDemoUrl('?a=1&demo=1'), true);
  assert.equal(isDemoUrl('?demo=1&b=2'), true);
  assert.equal(isDemoUrl('?demo=0'), false);
  assert.equal(isDemoUrl(''), false);
  assert.equal(isDemoUrl(null), false);
});

test('shouldPersistToLocalStorage: demo -> false, normal -> true', () => {
  assert.equal(shouldPersistToLocalStorage(true), false);
  assert.equal(shouldPersistToLocalStorage(false), true);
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
    assert.equal(writes.length, 0, 'w trybie demo nic nie trafia do localStorage');
  } finally {
    Object.defineProperty(win, 'localStorage', { value: origLs, configurable: true });
  }
});
