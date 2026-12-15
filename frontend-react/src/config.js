/**
 * Konfiguracja frontendu Market Status.
 *
 * UWAGA: XSTATION_URL ustaw zgodnie z oficjalna strona XTB (xStation) i
 * potwierdź z uzytkownikiem przed wdrożeniem na produkcję.
 * Strona nie ma dostępu do konta XTB — przycisk tylko otwiera xStation w nowej karcie.
 */
export const XSTATION_URL = 'https://xstation5.com/'; // DO POTWIERDZENIA przez uzytkownika

export const INSTRUMENT_ORDER = ['us500', 'uk100', 'eurusd', 'usdjpy', 'gold'];

export const SYMBOL_DISPLAY_NAMES = {
  us500: 'US500',
  uk100: 'UK100',
  eurusd: 'EUR/USD',
  usdjpy: 'USD/JPY',
  gold: 'GOLD',
};

export const GROUP_LABELS = {
  INDEKSY: 'INDEKSY',
  USD: 'USD',
};

export function formatSymbolName(symbol) {
  if (!symbol) return '—';
  const key = String(symbol).toLowerCase();
  return SYMBOL_DISPLAY_NAMES[key] || String(symbol).toUpperCase();
}

export const DECIMALS = { us500: 2, uk100: 2, eurusd: 5, usdjpy: 3, gold: 3 };
export const PIP_SIZE = { us500: 1.0, uk100: 1.0, eurusd: 0.0001, usdjpy: 0.01, gold: 1.0 };

export const STATUS_LABELS = {
  READY: 'READY',
  WATCH: 'WATCH',
  NO_SETUP: 'NO_SETUP',
  DATA_ERROR: 'BŁĄD DANYCH',
  DATA_UNRELIABLE: 'NIWIARYGODNE DANE',
};

export const DEFAULT_CAPITAL = 10000; // PLN, domyślnie; zapisywane w localStorage
export const DEFAULT_RISK_PCT = 1; // %, domyślnie; zapisywane w localStorage
export const MAX_DATA_AGE_DAYS = 4;

// Wyświetlana w stopce aplikacji — tekst w jednym miejscu (plik konfiguracyjny frontendu).
export const FOOTER_NOTE =
  'Silnik w fazie testów - sygnały są podpowiedzią, nie rekomendacją. Wynik historyczny ok. 0R na transakcję.';

export const LOCALSTORAGE = {
  CAPITAL: 'ms_capital_pln',
  RISK_PCT: 'ms_risk_pct',
  SUBMITTED: 'ms_submitted_', // prefiks klucza: symbol+signal_bar_date
  DEMO_ACK: 'ms_demo_ack',
};

// Katalog danych zależny od środowiska (używany przez useMarketData).
// dev: output/ (wtyczka vite), produkcja: data/ (deploy.yml kopiuje artefakt).
export function dataDir() {
  return import.meta.env.DEV ? 'output' : 'data';
}

// Ścieżki kontraktu publikacji (bezpieczna publikacja OPS).
export const STATE_PATH = `${dataDir()}/state.json`;
export const LAST_GOOD_PATH = `${dataDir()}/state.last_good.json`;

// Wersja schematu PublicationContract (źródło prawdy: backend).
export const PUBLICATION_SCHEMA_VERSION = '1.0.0';

// Domyślny interwał odświeżania (ms) — opcjonalne, użytkownik odświeża ręcznie.
export const REFRESH_INTERVAL_MS = 60000;

