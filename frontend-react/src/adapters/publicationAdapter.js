/* Centralny adapter danych frontendu dla PublicationContract.
 *
 * - pobiera dane z właściwego źródła (output/state.json lub data/state.json);
 * - rozpoznaje schema_version i odrzuca nieznaną wersję;
 * - mapuje kontrakt na modele frontendu (types/contract.js);
 * - obsługuje brakujące i opcjonalne pola;
 * - rozróżnia: brak danych, błędny kontrakt, błąd pobierania;
 * - nie traktuje niekompletnego przebiegu (FAILED / NO_CURRENT_DATA) jako sukcesu;
 * - odróżnia aktualny stan od ostatniego poprawnego (state.last_good.json);
 * - zachowuje run_id, generated_at, last_good_analysis_at.
 */

import {
  FrontendState,
  PublicationModel,
  InstrumentModel,
  DATA_SOURCE,
  RUN_STATUS,
  SCHEMA_VERSION,
} from '../types/contract.js';

const RUN_STATUSES_COMPLETE = new Set([
  RUN_STATUS.FULL_SUCCESS,
  RUN_STATUS.PARTIAL_SUCCESS,
]);

function baseUrl() {
  const base = typeof import.meta !== 'undefined' && import.meta.env
    ? import.meta.env.BASE_URL || '/'
    : '/';
  return base.endsWith('/') ? base : base + '/';
}

function url(path) {
  return baseUrl() + path + '?v=' + Date.now();
}

async function fetchJson(path) {
  try {
    const res = await fetch(url(path), { cache: 'no-store' });
    if (!res.ok) {
      return { data: null, error: `HTTP ${res.status} dla ${path}` };
    }
    const data = await res.json();
    return { data, error: null };
  } catch (err) {
    return {
      data: null,
      error: err instanceof Error ? err.message : 'Błąd pobierania danych',
    };
  }
}

function isRunComplete(raw) {
  if (!raw || typeof raw !== 'object') return false;
  const status = raw.run_status;
  const instruments = Array.isArray(raw.instruments) ? raw.instruments : [];
  if (status === RUN_STATUS.FAILED) return false;
  if (status === RUN_STATUS.NO_CURRENT_DATA && instruments.length === 0) return false;
  return RUN_STATUSES_COMPLETE.has(status) || instruments.length > 0;
}

function contractHasBasicErrors(raw) {
  const errors = [];
  if (!raw || typeof raw !== 'object') {
    errors.push('Pusty lub nieprawidłowy kontrakt publikacji');
    return errors;
  }
  if (!raw.run_id) errors.push('Brak run_id w kontrakcie publikacji');
  if (!raw.generated_at) errors.push('Brak generated_at w kontrakcie publikacji');
  if (!Array.isArray(raw.instruments) || raw.instruments.length === 0) {
    errors.push('Brak instrumentów w kontrakcie publikacji');
  }
  return errors;
}

function mapContract(raw) {
  return new PublicationModel(raw);
}

export class PublicationAdapter {
  constructor({ statePath = null, lastGoodPath = null } = {}) {
    const isDev = typeof import.meta !== 'undefined' && import.meta.env
      ? import.meta.env.DEV
      : true;
    this.statePath = statePath || (isDev ? 'output/state.json' : 'data/state.json');
    this.lastGoodPath = lastGoodPath || (isDev ? 'output/state.last_good.json' : 'data/state.last_good.json');
  }

  async load() {
    const current = await fetchJson(this.statePath);

    if (current.error) {
      const lastGood = await this._loadLastGood();
      if (lastGood.data) {
        return new FrontendState({
          contract: mapContract(lastGood.data),
          source: DATA_SOURCE.LAST_GOOD,
          lastGood: mapContract(lastGood.data),
          fetchError: current.error,
        });
      }
      return new FrontendState({
        source: DATA_SOURCE.NONE,
        fetchError: current.error,
        error: current.error,
      });
    }

    const raw = current.data;

    const basicErrors = contractHasBasicErrors(raw);
    if (basicErrors.length > 0) {
      const lastGood = await this._loadLastGood();
      if (lastGood.data) {
        return new FrontendState({
          contract: mapContract(lastGood.data),
          source: DATA_SOURCE.LAST_GOOD,
          lastGood: mapContract(lastGood.data),
          error: basicErrors.join('; '),
          fetchError: null,
        });
      }
      return new FrontendState({
        source: DATA_SOURCE.NONE,
        error: basicErrors.join('; '),
        fetchError: null,
      });
    }

    if (raw.schema_version && raw.schema_version !== SCHEMA_VERSION) {
      const lastGood = await this._loadLastGood();
      if (lastGood.data) {
        return new FrontendState({
          contract: mapContract(lastGood.data),
          source: DATA_SOURCE.LAST_GOOD,
          lastGood: mapContract(lastGood.data),
          error: `Nieznana wersja schematu: ${raw.schema_version} (oczekiwano ${SCHEMA_VERSION})`,
          fetchError: null,
        });
      }
      return new FrontendState({
        source: DATA_SOURCE.NONE,
        error: `Nieznana wersja schematu: ${raw.schema_version} (oczekiwano ${SCHEMA_VERSION})`,
        fetchError: null,
      });
    }

    if (!isRunComplete(raw)) {
      const lastGood = await this._loadLastGood();
      if (lastGood.data) {
        return new FrontendState({
          contract: mapContract(lastGood.data),
          source: DATA_SOURCE.LAST_GOOD,
          lastGood: mapContract(lastGood.data),
          error: `Niekompletny przebieg (status: ${raw.run_status || '—'})`,
          fetchError: null,
        });
      }
      return new FrontendState({
        source: DATA_SOURCE.NONE,
        error: `Niekompletny przebieg (status: ${raw.run_status || '—'})`,
        fetchError: null,
      });
    }

    return new FrontendState({
      contract: mapContract(raw),
      source: DATA_SOURCE.CURRENT,
      lastGood: null,
      error: null,
      fetchError: null,
    });
  }

  async _loadLastGood() {
    return fetchJson(this.lastGoodPath);
  }
}

export function createAdapter() {
  return new PublicationAdapter();
}
