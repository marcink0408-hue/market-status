/** Pomocnicze formatowanie wartości w panelu zlecenia i tabelach (tylko prezentacja). */

export const PRICE_DECIMALS = {
  us500: 2,
  uk100: 2,
  gold: 2,
  silver: 2,
  copper: 2,
  eu50: 2,
  bitcoin: 2,
  eurusd: 4,
  europln: 4,
  usdpln: 4,
  usdjpy: 3,
};

function _decimalsFor(symbol) {
  const key = String(symbol || '').toLowerCase();
  return PRICE_DECIMALS[key] ?? 2;
}

export function roundDecimals(value, decimals) {
  if (value == null || !Number.isFinite(value)) return null;
  return Math.round(value * Math.pow(10, decimals)) / Math.pow(10, decimals);
}

/**
 * formatPrice(symbol, value)
 * Reguła: us500/uk100/gold/usdjpy = 2 miejsca, eurusd = 4 miejsca po przecinku.
 * Przecinek dziesiętny, bez separatora tysięcy (np. 3798,60).
 */
export function formatPrice(symbol, value) {
  const decimals = _decimalsFor(symbol);
  if (value == null || !Number.isFinite(value)) return '—';
  return roundDecimals(value, decimals).toFixed(decimals).replace('.', ',');
}

export function formatNumber(value, decimals = 2) {
  if (value == null || !Number.isFinite(value)) return '—';
  return roundDecimals(value, decimals).toFixed(decimals).replace('.', ',');
}

/**
 * Zamienia liczby w tekście opisu WATCH na sformatowane (pl-PL)
 * i usuwa fragment "(odległość ...)".
 * Tekst backendu nie jest zmieniany.
 */
export function formatWatchText(symbol, text) {
  if (text == null) return null;
  let out = String(text);
  // Usuń nawias z odległością ATR w całości, np. " (odległość 0.01 <= 1.5 ATR)"
  out = out.replace(/\s*\(odleg[lł]o[śćsc]ć[^)]*\)\s*/gi, ' ');
  out = out.replace(/\s+/, ' ').trim();
  // Jeden przebieg: każdy token liczbowy (kropka = separator dziesiętny z backendu)
  // zamieniany dokładnie raz przez formatPrice z zachowaniem przecinka dziesiętnego.
  out = out.replace(/\d+\.\d+/g, (m) => {
    const num = parseFloat(m);
    if (!Number.isFinite(num)) return m;
    return formatPrice(symbol, num);
  });
  return out;
}
export function formatPips(value) {
  if (value == null || !Number.isFinite(value)) return '—';
  return Math.round(value * 100) / 100;
}

export function formatPLN(value) {
  if (value == null || !Number.isFinite(value)) return '—';
  return value.toLocaleString('pl-PL', {
    style: 'currency',
    currency: 'PLN',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function formatPct(value, decimals = 2) {
  if (value == null || !Number.isFinite(value)) return '—';
  return roundDecimals(value, decimals).toLocaleString('pl-PL', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }) + ' %';
}

export function formatLots(value) {
  if (value == null || !Number.isFinite(value)) return '—';
  return value.toLocaleString('pl-PL', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
}

export function formatDateShort(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (!Number.isFinite(d.getTime())) return '—';
  return d.toLocaleDateString('pl-PL', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

/** Alias dla formatDateShort — używany w komponentach sygnałów. */
export const formatIsoShort = formatDateShort;

export function isRecentBar(lastBarDateIso, maxAgeDays = 4) {
  if (!lastBarDateIso) return false;
  const last = new Date(lastBarDateIso);
  if (!Number.isFinite(last.getTime())) return false;
  last.setUTCHours(0, 0, 0, 0);
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  const ageDays = (today - last) / (1000 * 60 * 60 * 24);
  return ageDays > maxAgeDays;
}

export function directionLabel(direction) {
  if (direction === 'LONG') return { label: 'Kupno', side: 'BUY', class: 'side-long' };
  if (direction === 'SHORT') return { label: 'Sprzedaż', side: 'SELL', class: 'side-short' };
  return { label: '—', side: null, class: 'side-none' };
}

export function statusColor(status) {
  switch (status) {
    case 'READY': return 'status-ready';
    case 'WATCH': return 'status-watch';
    case 'NO_SETUP': return 'status-nosetup';
    case 'DATA_ERROR': return 'status-error';
    default: return 'status-none';
  }
}

export function statusPl(status) {
  switch (status) {
    case 'READY': return 'GOTOWY';
    case 'WATCH': return 'CZEKAJ';
    case 'NO_SETUP': return 'BRAK SETUPU';
    case 'DATA_ERROR': return 'BŁĄD DANYCH';
    case 'DATA_UNRELIABLE': return 'NIWIARYGODNE DANE';
    default: return status;
  }
}

export function trendPl(regime) {
  switch (regime) {
    case 'UP': return 'WZROSTOWY';
    case 'DOWN': return 'SPADKOWY';
    default: return 'BOCZNY';
  }
}
