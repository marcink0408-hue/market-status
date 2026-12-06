import { test } from 'node:test';
import assert from 'node:assert/strict';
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
  assert.equal(r.lots, 0.05);
  assert.equal(r.reason, 'OK');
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
  assert.equal(r.lots, 0);
  assert.equal(r.reason, 'PONIZEJ_MIN_LOT');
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
  assert.equal(r.lots, 0);
  assert.equal(r.reason, 'UNVERIFIED_NO_LOTS');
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
  assert.equal(r.lots, 0);
  assert.equal(r.reason, 'BRAK_KURSU_FX');
});

test('riskAtMinLot: US500 przy min locie ~103.47 PLN', () => {
  const r = riskAtMinLot({
    minLot: 0.005,
    stopDistancePrice: 100,
    valuePerPoint: 50,
    fxToAccount: 4.1387,
  });
  assert.ok(Math.abs(r - 103.4675) < 0.01, `oczekiwano ~103.47, dostano ${r}`);
});

test('riskPctAtMinLot: 103.47 PLN z 10 000 PLN to ~1.03%', () => {
  const p = riskPctAtMinLot({ riskPln: 103.47, capital: 10000 });
  assert.ok(Math.abs(p - 1.0347) < 0.01, `oczekiwano ~1.03, dostano ${p}`);
});
