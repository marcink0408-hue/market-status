/** Pomocnicze formatowanie wartości w panelu zlecenia i tabelach (tylko prezentacja). */

export const PRICE_DECIMALS = {
  us500: 0,
  uk100: 0,
  gold: 0,
  usdjpy: { order: 2, chart: 2, watch: 0 },
  eurusd: 4,
};

function _decimalsFor(symbol, context) {
  const key = String(symbol || '').toLowerCase();
  const spec = PRICE_DECIMALS[key];
  if (spec === undefined) return 2;
  if (typeof spec === 'number') return spec;
  if (typeof spec === 'object') {
    const d = spec[context];
    if (d != null) return d;
    return spec.order ?? 2;
  }
  return 2;
}

export function roundDecimals(value, decimals) {
  if (value == null || !Number.isFinite(value)) return null;
  return Math.round(value * Math.pow(10, decimals)) / Math.pow(10, decimals);
}

/**
 * formatPrice(symbol, value, context)
 * context: 'order' | 'chart' | 'card' | 'watch' | 'banner' | null
 * us500/uk100/gold: 0 miejsc; usdjpy: watch/card 0, order/chart 2; eurusd: 4.
 */
export function formatPrice(symbol, value, context = null) {
  const decimals = _decimalsFor(symbol, context);
  if (value == null || !Number.isFinite(value)) return '—';
  return roundDecimals(value, decimals).toLocaleString('pl-PL', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/** Liczba wystąpienia w opisie WATCH (np. odległość ATR) – zawsze 2 miejsca. */
export function formatNumber(value, decimals = 2) {
  if (value == null || !Number.isFinite(value)) return '—';
  return roundDecimals(value, decimals).toLocaleString('pl-PL', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/**
 * Zamienia liczby w tekście opisu WATCH na sformatowane (pl-PL)
 * i usuwa fragment "(odległość ...)".
 * Tekst backendu nie jest zmieniany.
 */
export function formatWatchText(symbol, text) {
  if (text == null) return null;
  let out = String(text);
  // Usuń nawias z odległością ATR, np. " (odległość 1.60 <= 1.5 ATR)" lub " (odleglosc 65.00 <= 1.5 ATR)"
  out = out.replace(/\s*\(odleg[lł]o[śćsc]ć[^)]*\)\s*/i, ' ');
  out = out.replace(/\s*\(odległość[^)]*\)\s*/i, ' ');
  out = out.replace(/\s+/, ' ').trim();
  // Zamień wszystkie liczby (łącznie z kropką jako separatorem tysięcy/przecinkiem dziesiętnym)
  out = out.replace(/-?\d{1,3}(?:[ \u00A0.,]\d{3})*(?:[.,]\d+)?|-?\d+(?:[.,]\d+)?/g, (m) => {
    const num = parseFloat(m.replace(/[ \u00A0]/g, '').replace(',', '.'));
    if (!Number.isFinite(num)) return m;
    return formatPrice(symbol, num, 'watch');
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
