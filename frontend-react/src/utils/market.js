export const TIMEFRAMES = ['1H', '4H', '1D'];

const SYMBOL_DISPLAY_NAMES = {
  w20: 'WIG20',
  us500: 'US500',
  gold: 'GOLD',
  silver: 'SILVER',
  eurpln: 'EUR/PLN',
  eurusd: 'EUR/USD',
  usdpln: 'USD/PLN',
  usdjpy: 'USD/JPY',
  copper: 'COPPER',
  eu50: 'EU50',
  uk100: 'UK100',
};

export function formatSymbolName(symbol) {
  if (!symbol) return '—';
  const key = String(symbol).toLowerCase();
  return SYMBOL_DISPLAY_NAMES[key] || String(symbol).toUpperCase();
}

export function currentDecision(instrument) {
  const terminal = ['STOP_LOSS', 'TAKE_PROFIT', 'EXPIRED', 'INVALIDATED', 'NO_DATA'];
  if (terminal.includes(instrument?.signal_status)) return 'BRAK';
  // Zgodność wsteczna: stary JSON nie może pokazywać historycznej harmonicznej jako setupu.
  if (!instrument?.signal_status && ['historical', 'invalidated', 'target_reached', 'expired'].includes(instrument?.harmonic?.lifecycle)) return 'BRAK';
  return normalizeDecision(instrument?.decision);
}

const FOREX_PRECISION_SYMBOLS = ['eurusd', 'usdpln', 'eurpln', 'usdjpy', 'copper'];

export function getPricePrecision(symbol) {
  if (!symbol) return 0;
  return FOREX_PRECISION_SYMBOLS.includes(String(symbol).toLowerCase()) ? 2 : 0;
}

export function formatPrice(value, symbol) {
  if (value == null || value === '' || !Number.isFinite(Number(value))) return '—';
  return Number(value).toLocaleString('pl-PL', { maximumFractionDigits: getPricePrecision(symbol) });
}

export function formatDate(value, includeTime = false) {
  const date = new Date(value);
  if (!value || !Number.isFinite(date.getTime())) return '—';
  return date.toLocaleString('pl-PL', includeTime
    ? { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }
    : { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export function normalizeDecision(value) {
  const decision = String(value || '').toUpperCase();
  return ['LONG', 'SHORT'].includes(decision) ? decision : 'BRAK';
}

export function statusItems(status) {
  if (Array.isArray(status)) return status;
  return status?.decisions || status?.signals || status?.results || [];
}

export function timeframeData(instrument, timeframe) {
  return instrument?.timeframes?.[timeframe]
    || (timeframe === '1D' ? instrument?.timeframes?.Daily : null)
    || {};
}

function identityMatches(item, symbol, timeframe) {
  const itemSymbol = item?.symbol == null ? null : String(item.symbol).toLowerCase();
  const itemTimeframe = item?.timeframe === 'Daily' ? '1D' : item?.timeframe;
  return (itemSymbol == null || itemSymbol === symbol)
    && (itemTimeframe == null || itemTimeframe === timeframe);
}

function findInstrumentInStatus(statusData, symbol) {
  if (!Array.isArray(statusData)) return null;
  const key = String(symbol).toLowerCase();
  return statusData.find((item) => String(item?.symbol).toLowerCase() === key) || null;
}

function candlePatternMarkers(statusData, symbol, timeframe, times) {
  const instrument = findInstrumentInStatus(statusData, symbol);
  if (!instrument) return [];

  const tfKey = timeframe === '1D' ? '1D' : timeframe;
  const tfData = instrument.timeframes?.[tfKey]
    || (timeframe === '1D' ? instrument.timeframes?.Daily : null)
    || {};
  const patterns = Array.isArray(tfData.candles) ? tfData.candles : [];

  const markers = [];
  const seenKeys = new Set();
  // ETAP A1: formacje świecowe starsze niż 5 dni nie są prezentowane na wykresie.
  const lastTime = times.size ? Math.max(...times) : 0;
  const cutoff = lastTime ? lastTime - 5 * 86400 : 0;

  patterns.forEach((p) => {
    const t = Number(new Date(String(p.time || '').replace(' ', 'T')));
    if (!Number.isFinite(t)) return;
    const tSec = Math.floor(t / 1000);
    if (!times.has(tSec)) return;
    if (cutoff && (tSec < cutoff || tSec > lastTime)) return;

    const dir = String(p.direction || '').toLowerCase();
    if (dir !== 'bullish' && dir !== 'bearish' && dir !== 'neutral') return;

    const shortName = String(p.name || 'Formacja')
      .replace('Bullish ', '')
      .replace('Bearish ', '')
      .replace(' engulfing', '')
      .trim();
    if (!shortName || shortName === 'Formacja') return;

    const dedupKey = `${tSec}|${shortName}|${dir}`;
    if (seenKeys.has(dedupKey)) return;
    seenKeys.add(dedupKey);

    let position, color;
    if (dir === 'bullish') { position = 'belowBar'; color = '#35d07f'; }
    else if (dir === 'bearish') { position = 'aboveBar'; color = '#ff4d42'; }
    else { position = 'belowBar'; color = '#94a3b8'; }

    markers.push({
      time: tSec,
      position,
      color,
      shape: 'circle',
      text: `${shortName} · ${dir}`,
    });
  });

  return markers;
}

function validCandles(candles) {
  const byTime = new Map();
  (Array.isArray(candles) ? candles : []).forEach((candle) => {
    const values = ['time', 'open', 'high', 'low', 'close'].map((key) => Number(candle[key]));
    if (!values.every(Number.isFinite) || values[0] <= 0) return;
    const [time, open, high, low, close] = values;
    if (high < Math.max(open, close, low) || low > Math.min(open, close, high)) return;
    byTime.set(time, { time, open, high, low, close });
  });
  return [...byTime.values()].sort((a, b) => a.time - b.time);
}

export function getChartPayload(ohlc, statusData, selectedSymbol, timeframe = '4H', classicData = null) {
  // Wsteczna kompatybilność: getChartPayload(ohlc, symbol, timeframe)
  if (!Array.isArray(statusData)) {
    timeframe = selectedSymbol;
    selectedSymbol = statusData;
    statusData = null;
  }
  const symbol = String(selectedSymbol || '').toLowerCase();
  const container = ohlc?.symbols?.[symbol] || ohlc?.symbols?.[selectedSymbol];
  if (!symbol || !container) return null;

  const nested = container.timeframes?.[timeframe]
    || (timeframe === '1D' ? container.timeframes?.Daily : null);
  const isLegacy4H = timeframe === '4H' && Array.isArray(container.candles);
  const source = nested || (isLegacy4H ? container : null);
  if (!source || !identityMatches(source, symbol, timeframe)) return null;

  const candles = validCandles(source.candles);
  if (!candles.length) return null;
  const times = new Set(candles.map((candle) => candle.time));
  const ohlcMarkers = (source.markers || []).filter((marker) => (
    identityMatches(marker, symbol, timeframe) && times.has(Number(marker.time)) && marker.shape !== 'circle'
  ));
  const patternMarkers = candlePatternMarkers(statusData, symbol, timeframe, times);
  const markers = [...ohlcMarkers, ...patternMarkers];
  const lastTime = Math.max(...candles.map((candle) => candle.time));
  const harmonics = (source.harmonics || [])
    .filter((pattern) => {
      if (!identityMatches(pattern, symbol, timeframe)) return false;
      if (['forming', 'active'].includes(pattern.lifecycle) || !pattern.lifecycle) return true;
      const ended = Date.parse(pattern.closed_at || pattern.created_at || '') / 1000;
      return Number.isFinite(ended) && ended <= lastTime && lastTime - ended <= 5 * 86400;
    })
    .map((pattern) => ({
      ...pattern,
      symbol,
      timeframe,
      points: (pattern.points || [])
        .filter((point) => times.has(Number(point.time)) && Number.isFinite(Number(point.value)))
        .map((point) => ({ ...point, time: Number(point.time), value: Number(point.value) })),
    }))
    .filter((pattern) => pattern.points.length >= 2);

  const terminal = ['STOP_LOSS', 'TAKE_PROFIT', 'EXPIRED', 'INVALIDATED', 'NO_DATA'];
  const legacyHistoricalLevels = !source.signal_status && source.harmonics?.length > 0 && harmonics.length === 0;

  let levels;
  let effectiveLevelsTimeframe;

  if (timeframe === '4H') {
    // 4H: poziomy zawsze z bieżącego interwału (źródło prawdy)
    levels = terminal.includes(source.signal_status) || legacyHistoricalLevels ? {} : (source.levels || {});
    effectiveLevelsTimeframe = source.levels_timeframe || timeframe;
  } else {
    // 1H i 1D: poziomy ZAWSZE z setupu 4H (timeframes.4H.levels w głównym obiekcie instrumentu).
    // Nigdy nie pobieraj poziomów z source.levels bieżącego interwału — 4H jest jedynym źródłem prawdy.
    const levels4h = container.timeframes?.['4H']?.levels || {};
    levels = {
      entry: levels4h.entry != null ? Number(levels4h.entry) : null,
      stop: levels4h.stop != null ? Number(levels4h.stop) : null,
      target: levels4h.target != null ? Number(levels4h.target) : null,
    };
    // Jeśli wszystkie trzy są null (brak poziomów 4H), nie rysuj żadnych poziomów
    const allNull = Object.values(levels).every((v) => v == null);
    if (allNull) {
      levels = {};
    }
    effectiveLevelsTimeframe = '4H';
  }

  let classicPatterns = [];
  if (classicData) {
    const tfData = classicData.timeframes?.[timeframe] || classicData.timeframes?.[timeframe === '1D' ? 'Daily' : timeframe];
    const symPatterns = tfData?.symbols?.[symbol] || [];
    // ETAP A1: klasyczne formacje starsze niż 5 dni nie są prezentowane jako bieżące.
    const cutoff = lastTime ? lastTime - 5 * 86400 : 0;
    classicPatterns = symPatterns
      .filter((p) => {
        const iso = p.created_at || p.time || "";
        const t = Date.parse(String(iso));
        if (!Number.isFinite(t)) return false;
        const tSec = Math.floor(t / 1000);
        return !cutoff || (tSec >= cutoff && tSec <= lastTime);
      })
      .map((p) => ({
        ...p,
        timeframe,
        symbol,
      }));
  }

  return {
    ...source,
    symbol,
    timeframe,
    candles,
    markers,
    harmonics,
    classic_patterns: classicPatterns,
    levels,
    levels_timeframe: effectiveLevelsTimeframe,
    sr_zones: Array.isArray(source.sr_zones) ? source.sr_zones : [],
    sr_zones_timeframe: source.sr_zones_timeframe || timeframe,
    sr_zones_current_price: source.sr_zones_current_price != null ? source.sr_zones_current_price : null,
  };
}

const DELEGATED_PATTERN_IDS = new Set([
  'three_white_soldiers', 'three_black_crows', 'morning_star', 'morning_doji_star',
  'evening_star', 'evening_doji_star', 'rising_three_methods', 'falling_three_methods',
]);

export function normalizeCandlePattern(record) {
  if (!record || typeof record !== 'object') return null;
  const r = { ...record };
  const dir = String(r.direction || r.direction_mode || '').toLowerCase();
  r.direction = ['bullish', 'bearish', 'neutral'].includes(dir) ? dir : '—';
  r.name = r.name || r.pattern || '—';
  r.pattern_id = r.pattern_id || r.pattern || '—';
  r.id = r.id || '—';
  r.candle_count = Number.isFinite(Number(r.candle_count)) ? Number(r.candle_count) : '—';
  r.status = r.status || '—';
  r.progress = r.progress || '—';
  r.description = r.description || '—';
  r.detected_at = r.detected_at || '—';
  r.symbol = r.symbol || '—';
  r.timeframe = r.timeframe || '—';
  r.prediction = r.prediction && typeof r.prediction === 'object' ? r.prediction : {};
  r.expected_next = r.expected_next && typeof r.expected_next === 'object' ? r.expected_next : {};
  r.confirmation_conditions = Array.isArray(r.confirmation_conditions) ? r.confirmation_conditions : [];
  r.invalidation_conditions = Array.isArray(r.invalidation_conditions) ? r.invalidation_conditions : [];
  r.invalidation_level = r.invalidation_level != null ? r.invalidation_level : '—';
  r.candles = Array.isArray(r.candles) ? r.candles : [];
  return r;
}

// Wspólna funkcja filtrująca formacje świecowe starsze niż 5 dni.
// referenceTimeSec — czas odniesienia w sekundach Unixa (UTC).
// Zwraca true gdy rekord jest w oknie 5 dni lub ma niepoprawną/brak datę (nie odrzucamy poprawnych rekordów z powodu formatu).
export function isPatternRecent(record, referenceTimeSec) {
  if (!record || typeof record !== 'object') return false;
  const detected = record.detected_at ? Date.parse(String(record.detected_at)) : NaN;
  if (!Number.isFinite(detected)) {
    // Fallback na pole 'time' (używane w status.json timeframes.candles)
    const t = record.time ? Date.parse(String(record.time).replace(' ', 'T')) : NaN;
    if (!Number.isFinite(t)) return true; // niepoprawna/pusta data — nie crashujemy, zachowujemy rekord
    const detectedSec = Math.floor(t / 1000);
    const cutoff = referenceTimeSec - 5 * 86400;
    return detectedSec >= cutoff;
  }
  const detectedSec = Math.floor(detected / 1000);
  const cutoff = referenceTimeSec - 5 * 86400;
  return detectedSec >= cutoff;
}

export function getCandlePatterns(data, symbol, timeframe, referenceTimeSec = null) {
  if (!data || !data.symbols) return [];
  const symData = data.symbols[symbol];
  if (!symData) return [];
  const tfKey = timeframe === '1D' ? '1D' : timeframe;
  const patterns = Array.isArray(symData[tfKey]) ? symData[tfKey] : [];

  // Czas odniesienia: dane własne gdy dostępne, fallback do Date.now().
  let refSec = referenceTimeSec;
  if (refSec == null) {
    const detectedTimes = patterns
      .map((p) => (p.detected_at ? Date.parse(String(p.detected_at)) : NaN))
      .filter((t) => Number.isFinite(t));
    if (detectedTimes.length) {
      refSec = Math.floor(Math.max(...detectedTimes) / 1000);
    } else {
      refSec = Math.floor(Date.now() / 1000);
    }
  }
  const cutoff = refSec - 5 * 86400;

  return patterns
    .filter((record) => isPatternRecent(record, refSec))
    .map(normalizeCandlePattern);
}

function patternTimeSec(record) {
  const candles = Array.isArray(record.candles) && record.candles.length
    ? record.candles : [];
  const last = candles[candles.length - 1];
  const iso = last && last.time ? String(last.time) : null;
  if (!iso || typeof iso !== 'string') return null;
  const t = Number(new Date(String(iso).replace(' ', 'T')));
  return Number.isFinite(t) ? Math.floor(t / 1000) : null;
}

export function candlePatternMarkersFromPatterns(candlePatterns, symbol, timeframe, chartTimes, referenceTimeSec = null) {
  const symbolKey = String(symbol || '').toLowerCase();
  const tfKey = timeframe === '1D' ? '1D' : timeframe;
  const symData = candlePatterns?.symbols?.[symbolKey];
  if (!symData || !Array.isArray(symData[tfKey])) return [];

  // Czas odniesienia: najnowszy czas ze świec wykresu lub fallback do Date.now().
  let refSec = referenceTimeSec;
  if (refSec == null) {
    const timesArray = Array.isArray(chartTimes) ? chartTimes : [...(chartTimes || [])];
    refSec = timesArray.length ? Math.max(...timesArray) : Math.floor(Date.now() / 1000);
  }

  // Grupuj po pattern_id, wybierz najnowsze wykrycie per rodzina (po detected_at, potem czasie świecy)
  const byFamily = new Map();
  symData[tfKey].forEach((record) => {
    if (!record || record.pattern_id == null) return;
    if (DELEGATED_PATTERN_IDS.has(String(record.pattern_id))) return;
    // Filtruj formacje starsze niż 5 dni (wspólna funkcja)
    if (!isPatternRecent(record, refSec)) return;
    const tSec = patternTimeSec(record);
    if (tSec === null) return;
    if (!(chartTimes instanceof Set) || !chartTimes.has(tSec)) return;
    const prev = byFamily.get(record.pattern_id);
    const detected = record.detected_at ? Date.parse(record.detected_at) : 0;
    if (!prev || detected > prev.detected ||
        (detected === prev.detected && tSec > prev.tSec)) {
      byFamily.set(record.pattern_id, { record, tSec, detected });
    }
  });

  const markers = [];
  byFamily.forEach((entry) => {
    const r = entry.record;
    const dir = String(r.direction || '').toLowerCase();
    let position, color;
    if (dir === 'bullish') { position = 'belowBar'; color = '#35d07f'; }
    else if (dir === 'bearish') { position = 'aboveBar'; color = '#ff4d42'; }
    else { position = 'belowBar'; color = '#94a3b8'; }

    const shortName = String(r.name || r.pattern_id || 'Formacja')
      .replace(/^[_-]/g, '').replace(/[_-]+/g, ' ').trim() || 'Formacja';
    markers.push({
      time: entry.tSec,
      position,
      color,
      shape: 'circle',
      text: `${shortName} · ${dir === 'neutral' ? 'neutralna' : dir}`,
      type: 'candle_pattern',
    });
  });
  return markers;
}

export function harmonicLinePoints(pattern) {
  const byTime = new Map();
  (pattern?.points || []).forEach((point) => {
    if (Number.isFinite(point.time) && Number.isFinite(point.value)) byTime.set(point.time, point);
  });
  return [...byTime.values()].sort((a, b) => a.time - b.time);
}

export function chartMarkers(payload) {
  const markers = [...(payload?.markers || [])];
  (payload?.harmonics || []).forEach((pattern) => {
    const bullish = pattern.direction === 'bullish';
    pattern.points.forEach((point) => {
      const isCompletion = point.label === 'D' || point.label === 'D?' || (pattern.status === 'forming' && point.label === 'C');
      markers.push({
        time: point.time,
        position: bullish ? 'belowBar' : 'aboveBar',
        color: bullish ? '#35d07f' : '#ff4d42',
        shape: 'circle',
        text: isCompletion
          ? `${String(pattern.name || 'H').toUpperCase()} · ${bullish ? 'WZROSTOWA' : 'SPADKOWA'} ${point.label || ''}`
          : point.label || '',
      });
    });
  });
  return markers.sort((a, b) => Number(a.time) - Number(b.time));
}

export function dedupMarkers(markers) {
  if (!Array.isArray(markers)) return [];
  const seen = new Set();
  const result = [];
  for (const m of markers) {
    if (!m || typeof m !== 'object') continue;
    const key = `${Number(m.time) || 0}|${m.position || ''}|${m.text || ''}|${m.shape || ''}`;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(m);
  }
  return result;
}

function toValidPriceLevel(value) {
  if (value === null || value === undefined) return null;
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

function parseIsoToUnixSeconds(iso) {
  if (!iso || typeof iso !== 'string') return null;
  const t = Number(new Date(String(iso).replace(' ', 'T')));
  return Number.isFinite(t) ? Math.floor(t / 1000) : null;
}

export function candlePredictionMarkers(candlePartials, symbol, timeframe, chartTimes) {
  const symbolKey = String(symbol || '').toLowerCase();
  const tfKey = timeframe === '1D' ? '1D' : timeframe;

  const symData = candlePartials?.symbols?.[symbolKey];
  if (!symData) {
    return { markers: [], missingElement: null, levels: { confirmationThreshold: null, invalidationLevel: null } };
  }

  const partials = Array.isArray(symData[tfKey]) ? symData[tfKey] : [];

  // Wyłącznie FORMING i CANDIDATE
  const incomplete = partials.filter((p) => p && (p.status === 'FORMING' || p.status === 'CANDIDATE'));
  if (incomplete.length === 0) {
    return { markers: [], missingElement: null, levels: { confirmationThreshold: null, invalidationLevel: null } };
  }

  // Sortuj malejąco po czasie ostatniej rozpoznanej świecy, potem po detected_at
  incomplete.sort((a, b) => {
    const aLast = a.candles && a.candles.length > 0 ? parseIsoToUnixSeconds(a.candles[a.candles.length - 1].time) : 0;
    const bLast = b.candles && b.candles.length > 0 ? parseIsoToUnixSeconds(b.candles[b.candles.length - 1].time) : 0;
    if (bLast !== aLast) return bLast - aLast;
    return Date.parse(b.detected_at || '') - Date.parse(a.detected_at || '');
  });

  const formation = incomplete[0];
  if (!formation) {
    return { markers: [], missingElement: null, levels: { confirmationThreshold: null, invalidationLevel: null } };
  }

  const dir = String(formation.direction || '').toLowerCase();
  const isBullish = dir === 'bullish';
  const isBearish = dir === 'bearish';

  const directionColor = isBullish ? '#35d07f' : isBearish ? '#ff4d42' : '#94a3b8';

  // Markery rozpoznanych świec
  const markers = [];
  const seenTimes = new Set();

  (formation.candles || []).forEach((candle) => {
    if (!candle || !candle.time) return;

    const tSec = parseIsoToUnixSeconds(candle.time);
    if (tSec === null) return;

    // Timestamp musi istnieć w rzeczywistych świecach wykresu
    if (!(chartTimes instanceof Set) || !chartTimes.has(tSec)) return;

    // Nie duplikuj markerów w tym samym czasie
    if (seenTimes.has(tSec)) return;
    seenTimes.add(tSec);

    const role = candle.role != null ? String(candle.role) : '?';
    const total = formation.total != null ? formation.total : '?';
    const position = isBullish ? 'belowBar' : isBearish ? 'aboveBar' : 'belowBar';

    markers.push({
      time: tSec,
      position,
      color: directionColor,
      shape: 'square',
      text: `${role}/${total}`,
      type: 'recognized',
    });
  });

  // Oznaczenie brakującego elementu — przy ostatniej istniejącej świecy formacji
  let missingElement = null;
  const lastCandle = formation.candles && formation.candles.length > 0
    ? formation.candles[formation.candles.length - 1]
    : null;

  if (lastCandle && lastCandle.time) {
    const tSec = parseIsoToUnixSeconds(lastCandle.time);
    if (tSec !== null && (chartTimes instanceof Set) && chartTimes.has(tSec)) {
      const expectedDir = formation.prediction?.expected_direction || dir;
      const missingPos = isBullish ? 'aboveBar' : isBearish ? 'belowBar' : 'aboveBar';

      missingElement = {
        time: tSec,
        position: missingPos,
        color: '#fbbf24',
        shape: 'triangle',
        text: 'OCZEKIWANA NASTĘPNA ŚWIECA',
        type: 'missing',
        expectedDirection: expectedDir,
        geometryText: formation.prediction?.expected_geometry?.required || '',
      };
    }
  }

  // Poziomy cenowe — tylko prawidłowe, skończone liczby
  const confirmationThreshold = toValidPriceLevel(formation.prediction?.confirmation_threshold);
  const invalidationLevel = toValidPriceLevel(formation.prediction?.invalidation_level);

  return {
    markers,
    missingElement,
    levels: {
      confirmationThreshold,
      invalidationLevel,
    },
  };
}
