/* Typy frontendu mapowane z PublicationContract (backend, źródło prawdy).
 * Frontend nie oblicza sygnałów — tylko interpretuje i prezentuje.
 */

export const SCHEMA_VERSION = '1.0.0';

// --- Statusy świeżości danych (backend FreshnessLevel) ---
export const FRESHNESS = {
  CURRENT: 'CURRENT',
  DELAYED_OK: 'DELAYED_OK',
  STALE: 'STALE',
  INCOMPLETE: 'INCOMPLETE',
  UNRELIABLE: 'UNRELIABLE',
};

// --- Statusy przebiegu (EngineRunReport / PublicationContract) ---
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
  constructor({
    symbol, xtb_symbol, group, price, atr, atr_pct, regime, status,
    signal, order_ticket, correlation_warning, watch_text, reason, error,
    lot_info, strategies, najlepsza,
    data_freshness, last_bar_time, data_age_days, data_reliable,
    run_id, generated_at, source,
    // Nowy system postępu setupu — światła drogowe
    long_stage, short_stage, long_direction, short_direction,
    checklist_long, checklist_short, missing_long, missing_short,
    long_insufficient_data, short_insufficient_data,
    // Wskaźniki D1
    ema200, ema9, ema107, supertrend_value, supertrend_direction,
  }) {
    this.symbol = symbol;
    this.xtb_symbol = xtb_symbol;
    this.group = group;
    this.price = price;
    this.atr = atr;
    this.atr_pct = atr_pct;
    this.regime = regime;
    this.status = status;
    this.signal = signal || null;
    this.order_ticket = order_ticket || null;
    this.correlation_warning = correlation_warning || [];
    this.watch_text = watch_text || null;
    this.reason = reason || null;
    this.error = error || null;
    this.lot_info = lot_info || null;
    this.strategies = strategies || [];
    this.najlepsza = najlepsza || null;
    this.data_freshness = data_freshness || {};
    this.last_bar_time = last_bar_time || null;
    this.data_age_days = data_age_days || null;
    this.data_reliable = data_reliable !== false;
    this.run_id = run_id || null;
    this.generated_at = generated_at || null;
    this.source = source || DATA_SOURCE.NONE;
    // Nowy system postępu setupu
    this.long_stage = long_stage != null ? long_stage : 0;
    this.short_stage = short_stage != null ? short_stage : 0;
    this.long_direction = long_direction || 'NONE';
    this.short_direction = short_direction || 'NONE';
    this.checklist_long = checklist_long || [];
    this.checklist_short = checklist_short || [];
    this.missing_long = missing_long || [];
    this.missing_short = missing_short || [];
    this.long_insufficient_data = long_insufficient_data === true;
    this.short_insufficient_data = short_insufficient_data === true;
    // Wskaźniki D1
    this.ema200 = ema200;
    this.ema9 = ema9;
    this.ema107 = ema107;
    this.supertrend_value = supertrend_value;
    this.supertrend_direction = supertrend_direction || 'NONE';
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
