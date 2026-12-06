/**
 * Obliczanie lotów w przeglądarce — lustrzane odbicie core/risk.lots_for_risk (Python).
 * Kapitał i ryzyko pochodzą wyłącznie z localStorage użytkownika; nigdy nie są
 * wysyłane ani zapisywane w repozytorium.
 *
 * Zasady (identycznie jak w core/risk.py):
 * - valuePerPoint null -> 0 lotow, UNVERIFIED_NO_LOTS
 * - brak kursu FX -> 0 lotow, BRAK_KURSU_FX
 * - slDistance <= 0 -> 0 lotow, NIEPOPRAWNY_SL
 * - wartosc SL na 1 lot = stopDistancePrice * valuePerPoint * fxToAccount (PLN)
 * - surowa liczba lotow = risk / wartosc SL na 1 lot
 * - zaokraglenie W DOL do lot_step (Math.floor)
 * - jesli wynik < min_lot -> 0 lotow, PONIZEJ_MIN_LOT (z ryzykiem przy min locie)
 */
export function lotsForRisk({
  riskAmountAccount,
  stopDistancePrice,
  valuePerPoint,
  fxToAccount,
  minLot,
  lotStep,
}) {
  if (valuePerPoint == null) {
    return { lots: 0, reason: 'UNVERIFIED_NO_LOTS' };
  }
  if (fxToAccount == null || fxToAccount <= 0) {
    return { lots: 0, reason: 'BRAK_KURSU_FX' };
  }
  if (stopDistancePrice <= 0) {
    return { lots: 0, reason: 'NIEPOPRAWNY_SL' };
  }

  const slValuePerLot = stopDistancePrice * valuePerPoint * fxToAccount; // PLN na 1 lot
  if (slValuePerLot <= 0) {
    return { lots: 0, reason: 'NIEPOPRAWNY_SL' };
  }

  const lotsRaw = riskAmountAccount / slValuePerLot;
  if (lotsRaw <= 0) {
    return { lots: 0, reason: 'RYZYKO_ZEROWE' };
  }

  const steps = Math.floor(lotsRaw / lotStep + 1e-12);
  const lots = Math.round(steps * lotStep * 1e10) / 1e10;

  if (lots < minLot - 1e-12) {
    return { lots: 0, reason: 'PONIZEJ_MIN_LOT' };
  }

  return { lots, reason: 'OK' };
}

/** Wartość SL na minimalnym locie (PLN) — komunikat gdy wynik < min_lot. */
export function riskAtMinLot({ minLot, stopDistancePrice, valuePerPoint, fxToAccount }) {
  if (minLot == null || stopDistancePrice <= 0 || valuePerPoint == null || fxToAccount == null || fxToAccount <= 0) {
    return null;
  }
  return minLot * stopDistancePrice * valuePerPoint * fxToAccount;
}

/** Ryzyko przy minimalnym locie jako % kapitału. */
export function riskPctAtMinLot({ riskPln, capital }) {
  if (!capital || capital <= 0 || riskPln == null) return null;
  return (riskPln / capital) * 100;
}
