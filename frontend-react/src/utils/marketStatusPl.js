/* Etykiety po polsku dla wartości z backendu.
 * Frontend tylko tłumaczy — nie oblicza ani nie wymyśla progów.
 */

import {
  DIRECTION, SETUP_QUALITY, READINESS, LIFECYCLE,
  FRESHNESS, RUN_STATUS,
} from '../types/contract.js';

export function directionPl(direction) {
  switch (direction) {
    case DIRECTION.LONG: return { label: 'Trend wzrostowy', short: 'LONG', class: 'dir-long' };
    case DIRECTION.SHORT: return { label: 'Trend spadkowy', short: 'SHORT', class: 'dir-short' };
    default: return { label: 'Brak jednoznacznego kierunku', short: '—', class: 'dir-none' };
  }
}

export function setupQualityPl(quality) {
  switch (quality) {
    case SETUP_QUALITY.STRONG: return { label: 'Jakość konfiguracji: silna', class: 'sq-strong' };
    case SETUP_QUALITY.MODERATE: return { label: 'Jakość konfiguracji: umiarkowana', class: 'sq-moderate' };
    case SETUP_QUALITY.WEAK: return { label: 'Jakość konfiguracji: słaba', class: 'sq-weak' };
    default: return { label: 'Brak oceny', class: 'sq-none' };
  }
}

export function readinessPl(readiness) {
  switch (readiness) {
    case READINESS.READY: return { label: 'Gotowe wejście', class: 'rd-ready' };
    case READINESS.WATCH: return { label: 'Obserwuj (czekanie na trigger H1)', class: 'rd-watch' };
    default: return { label: 'Brak setupu', class: 'rd-nosetup' };
  }
}

export function lifecyclePl(status) {
  switch (status) {
    case LIFECYCLE.CANDIDATE: return { label: 'Kandydat', class: 'lc-candidate' };
    case LIFECYCLE.ACTIVE: return { label: 'Aktywny', class: 'lc-active' };
    case LIFECYCLE.ENTRY_REACHED: return { label: 'Osiągnięto Entry', class: 'lc-entry' };
    case LIFECYCLE.TARGET_REACHED: return { label: 'Cel (TP) osiągnięty', class: 'lc-target' };
    case LIFECYCLE.STOP_LOSS_REACHED: return { label: 'Stop Loss osiągnięty', class: 'lc-sl' };
    case LIFECYCLE.INVALIDATED: return { label: 'Unieważniony', class: 'lc-invalidated' };
    case LIFECYCLE.EXPIRED: return { label: 'Wygasł (5 dni)', class: 'lc-expired' };
    case LIFECYCLE.CANCELLED: return { label: 'Anulowany', class: 'lc-cancelled' };
    case LIFECYCLE.CLOSED: return { label: 'Zamknięty', class: 'lc-closed' };
    default: return { label: status, class: 'lc-none' };
  }
}

export function freshnessPl(level) {
  switch (level) {
    case FRESHNESS.CURRENT: return { label: 'Aktualne', class: 'fs-current' };
    case FRESHNESS.DELAYED_OK: return { label: 'Opóźnione, dopuszczalne', class: 'fs-delayed' };
    case FRESHNESS.STALE: return { label: 'Nieaktualne (STALE)', class: 'fs-stale' };
    case FRESHNESS.INCOMPLETE: return { label: 'Niekompletne dane', class: 'fs-incomplete' };
    case FRESHNESS.UNRELIABLE: return { label: 'Niewiarygodne dane', class: 'fs-unreliable' };
    default: return { label: level || '—', class: 'fs-none' };
  }
}

export function runStatusPl(status) {
  switch (status) {
    case RUN_STATUS.FULL_SUCCESS: return { label: 'Pełny sukces', class: 'rs-full' };
    case RUN_STATUS.PARTIAL_SUCCESS: return { label: 'Częściowy sukces', class: 'rs-partial' };
    case RUN_STATUS.NO_CURRENT_DATA: return { label: 'Brak aktualnych danych', class: 'rs-no-data' };
    case RUN_STATUS.PROVIDER_ERROR: return { label: 'Błąd dostawcy', class: 'rs-provider' };
    case RUN_STATUS.ENGINE_ERROR: return { label: 'Błąd silnika', class: 'rs-engine' };
    case RUN_STATUS.SAVE_ERROR: return { label: 'Błąd zapisu', class: 'rs-save' };
    case RUN_STATUS.PUBLISH_ERROR: return { label: 'Błąd publikacji', class: 'rs-publish' };
    case RUN_STATUS.FAILED: return { label: 'Przebieg nieudany', class: 'rs-failed' };
    default: return { label: status || '—', class: 'rs-none' };
  }
}

export function instrumentStatusPl(status) {
  switch (status) {
    case 'READY': return { label: 'Gotowy', class: 'is-ready' };
    case 'WATCH': return { label: 'Obserwuj', class: 'is-watch' };
    case 'NO_SETUP': return { label: 'Brak setupu', class: 'is-nosetup' };
    case 'DATA_ERROR': return { label: 'Błąd danych', class: 'is-error' };
    case 'DATA_UNRELIABLE': return { label: 'Niewiarygodne dane', class: 'is-error' };
    default: return { label: status || '—', class: 'is-none' };
  }
}

export function evidencePl(status) {
  if (status === 'KANDYDAT') return { label: 'KANDYDAT', class: 'ev-kandydat' };
  if (status === 'OBSERWACJA') return { label: 'OBSERWACJA', class: 'ev-obserwacja' };
  return null;
}

export function rrLabel(rr) {
  if (rr == null || !Number.isFinite(rr)) return '—';
  return `RR ${rr.toFixed(2)}`;
}

export function formatRunId(runId) {
  if (!runId) return '—';
  return String(runId).slice(0, 8);
}

export function formatIsoShort(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (!Number.isFinite(d.getTime())) return '—';
  return d.toLocaleString('pl-PL', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}
