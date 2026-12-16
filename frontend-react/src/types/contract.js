/* Typy frontendu mapowane z PublicationContract (backend, źródło prawdy).
 * Frontend nie oblicza sygnałów — tylko interpretuje i prezentuje.
 */

export const SCHEMA_VERSION = '2.0.0';

// --- Statusy danych (backend DataStatus) ---
export const DATA_STATUS = {
  AKTUALNE: 'AKTUALNE',
  NIEAKTUALNE: 'NIEAKTUALNE',
  NIEWIARYGODNE: 'NIEWIARYGODNE',
  ZA_MALO_HISTORII: 'ZA MAŁO HISTORII',
};

// --- Statusy lampki ---
export const LAMP_STATUS = {
  GREEN: 'GREEN',
  RED: 'RED',
  GRAY: 'GRAY',
};

// --- Etapy ---
export const STAGE = {
  BRAK: 0,
  OBSERWACJA: 1,
  POTWIERDZENIE: 2,
  PELNY_SYGNAL: 3,
};

// --- Statusy przebiegu ---
export const RUN_STATUS = {
  FULL_SUCCESS: 'FULL_SUCCESS',
  PARTIAL_SUCCESS: 'PARTIAL_SUCCESS',
  NO_CURRENT_DATA: 'NO_CURRENT_DATA',
  PROVIDER_ERROR: 'PROVIDER_ERROR',
  ENGINE_ERROR: 'ENGINE_ERROR',
  SAVE_ERROR: 'SAVE_ERROR',
  PUBLISH_ERROR: 'PUBLISH_ERROR',
  FAILED: 'FAILED',
};

// --- Kierunki rynku ---
export const DIRECTION = {
  LONG: 'LONG',
  SHORT: 'SHORT',
  NONE: 'NONE',
};

// --- Jakość konfiguracji (setup_quality) ---
export const SETUP_QUALITY = {
  NONE: 'NONE',
  WEAK: 'WEAK',
  MODERATE: 'MODERATE',
  STRONG: 'STRONG',
};

// --- Gotowość wejścia (readiness) ---
export const READINESS = {
  READY: 'READY',
  WATCH: 'WATCH',
  NO_SETUP: 'NO_SETUP',
};

// --- Statusy lifecycle sygnału (backend SignalStatus / signals/lifecycle.py) ---
export const LIFECYCLE = {
  CANDIDATE: 'CANDIDATE',
  ACTIVE: 'ACTIVE',
  ENTRY_REACHED: 'ENTRY_REACHED',
  TARGET_REACHED: 'TARGET_REACHED',
  STOP_LOSS_REACHED: 'STOP_LOSS_REACHED',
  INVALIDATED: 'INVALIDATED',
  EXPIRED: 'EXPIRED',
  CANCELLED: 'CANCELLED',
  CLOSED: 'CLOSED',
};

// Statusy terminalne i monitorowane.
export const TERMINAL_STATUSES = new Set([
  LIFECYCLE.INVALIDATED,
  LIFECYCLE.EXPIRED,
  LIFECYCLE.CANCELLED,
  LIFECYCLE.CLOSED,
]);

export const MONITORABLE_STATUSES = new Set([
  LIFECYCLE.ACTIVE,
  LIFECYCLE.ENTRY_REACHED,
  LIFECYCLE.TARGET_REACHED,
]);

// --- Typy źródła danych frontendu ---
export const DATA_SOURCE = {
  CURRENT: 'current',
  LAST_GOOD: 'last_good',
  NONE: 'none',
};

// --- Modele frontendu (mapowane z kontraktu) ---

export class InstrumentModel {
  constructor(raw) {
    this.symbol = raw && raw.symbol;
    this.name = raw && raw.name;
    this.provider_symbol = raw && raw.provider_symbol;
    this.price = raw && raw.price;
    this.price_time = raw && raw.price_time;
    this.timeframes = raw && raw.timeframes || {};
  }

  getTimeframe(tf) {
    return this.timeframes[tf] || {};
  }
}

export class PublicationModel {
  constructor(raw) {
    this.schema_version = raw && raw.schema_version;
    this.engine_version = raw && raw.engine_version;
    this.run_id = raw && raw.run_id;
    this.generated_at = raw && raw.generated_at;
    this.last_good_analysis_at = raw && raw.last_good_analysis_at;
    this.run_status = raw && raw.run_status;
    this.data_status = raw && raw.data_status;
    this.diagnostics = raw && raw.diagnostics || {};
    this.warnings = raw && raw.warnings || [];
    this.data_freshness = raw && raw.data_freshness || {};
    this.instruments = (raw && raw.instruments || []).map((i) => new InstrumentModel(i));
    this.active_signals = raw && raw.active_signals || [];
    this.candidates = raw && raw.candidates || [];
    this.events = raw && raw.events || [];
    this.lifecycle_statuses = raw && raw.lifecycle_statuses || {};
  }

  get instrumentBySymbol() {
    const map = {};
    for (const inst of this.instruments) map[inst.symbol] = inst;
    return map;
  }

  get symbols() {
    return this.instruments.map((i) => i.symbol);
  }

  isUnknownSchema() {
    return this.schema_version && this.schema_version !== SCHEMA_VERSION;
  }
}

// Stan frontendu po adaptacji.
export class FrontendState {
  constructor({ contract, error, fetchError, source, lastGood }) {
    this.contract = contract; // PublicationModel lub null
    this.error = error; // komunikat błędu kontraktu (string lub null)
    this.fetchError = fetchError; // błąd pobierania sieci (string lub null)
    this.source = source || DATA_SOURCE.NONE; // current / last_good / none
    this.lastGood = lastGood || null; // PublicationModel z ostatniego poprawnego stanu
    this.isLoading = false;
    this.hasData = Boolean(contract && contract.instruments && contract.instruments.length > 0);
    this.isLastGoodFallback = source === DATA_SOURCE.LAST_GOOD;
  }
}
