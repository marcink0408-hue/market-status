import { test, expect } from 'vitest';
import {
  lotsForRisk,
  riskAtMinLot,
  riskPctAtMinLot,
} from '../src/utils/lot.js';

test('lotsForRisk: EURUSD ryzyko 100 PLN, SL 0.0050, USDPLN 4.0 -> 0.05 lota', () => {
  const r = lotsForRisk({
    riskAmountAccount: 100,
    stopDistancePrice: 0.0050,
    valuePerPoint: 100000,
    fxToAccount: 4.0,
    minLot: 0.01,
    lotStep: 0.01,
  });
  expect(r.lots).toBe(0.05);
  expect(r.reason).toBe('OK');
});

test('lotsForRisk: US500 ryzyko 100 PLN, SL 100 pkt, USDPLN 4.1387 -> 0 lotow (ponizej min_lot)', () => {
  const r = lotsForRisk({
    riskAmountAccount: 100,
    stopDistancePrice: 100,
    valuePerPoint: 50,
    fxToAccount: 4.1387,
    minLot: 0.005,
    lotStep: 0.005,
  });
  expect(r.lots).toBe(0);
  expect(r.reason).toBe('PONIZEJ_MIN_LOT');
});

test('lotsForRisk: value_per_point null -> UNVERIFIED_NO_LOTS', () => {
  const r = lotsForRisk({
    riskAmountAccount: 100,
    stopDistancePrice: 10,
    valuePerPoint: null,
    fxToAccount: 4.0,
    minLot: 0.001,
    lotStep: 0.001,
  });
  expect(r.lots).toBe(0);
  expect(r.reason).toBe('UNVERIFIED_NO_LOTS');
});

test('lotsForRisk: brak kursu FX -> BRAK_KURSU_FX', () => {
  const r = lotsForRisk({
    riskAmountAccount: 100,
    stopDistancePrice: 10,
    valuePerPoint: 100,
    fxToAccount: null,
    minLot: 0.01,
    lotStep: 0.01,
  });
  expect(r.lots).toBe(0);
  expect(r.reason).toBe('BRAK_KURSU_FX');
});

test('riskAtMinLot: US500 przy min locie ~103.47 PLN', () => {
  const r = riskAtMinLot({
    minLot: 0.005,
    stopDistancePrice: 100,
    valuePerPoint: 50,
    fxToAccount: 4.1387,
  });
  expect(Math.abs(r - 103.4675) < 0.01).toBe(true, `oczekiwano ~103.47, dostano ${r}`);
});

test('riskPctAtMinLot: 103.47 PLN z 10 000 PLN to ~1.03%', () => {
  const p = riskPctAtMinLot({ riskPln: 103.47, capital: 10000 });
  expect(Math.abs(p - 1.0347) < 0.01).toBe(true, `oczekiwano ~1.03, dostano ${p}`);
});
