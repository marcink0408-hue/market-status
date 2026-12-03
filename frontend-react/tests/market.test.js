import test from 'node:test';
import assert from 'node:assert/strict';
import {
  chartMarkers,
  candlePredictionMarkers,
  currentDecision,
  dedupMarkers,
  formatPrice,
  formatSymbolName,
  getChartPayload,
} from '../src/utils/market.js';

const candles = [
  { time: 100, open: 1, high: 1.2, low: 0.9, close: 1.1 },
  { time: 200, open: 1.1, high: 1.3, low: 1, close: 1.2 },
  { time: 300, open: 1.2, high: 1.4, low: 1.1, close: 1.3 },
];

function payload(symbol = 'eurusd', timeframe = '4H') {
  return {
    symbol, timeframe, candles,
    markers: [{ time: 100, symbol, timeframe, text: 'Hammer' }],
    harmonics: [{
      name: 'Butterfly', symbol, timeframe, direction: 'bullish', status: 'completed',
      points: [
        { time: 100, value: 1, label: 'X' }, { time: 200, value: 1.3, label: 'A' },
        { time: 300, value: 1.1, label: 'B' },
      ],
    }],
    levels: { entry: 1.2, stop: 1, target: 1.5 }, levels_timeframe: timeframe,
  };
}

test('selects the requested timeframe instead of substituting 4H', () => {
  const hourly = { ...payload('eurusd', '1H'), candles: candles.map((c) => ({ ...c, close: 1.15 })) };
  const data = { symbols: { eurusd: { timeframes: { '4H': payload(), '1H': hourly } } } };
  const result = getChartPayload(data, 'eurusd', '1H');
  assert.equal(result.timeframe, '1H');
  assert.equal(result.candles[0].close, 1.15);
});

test('rejects a chart whose source belongs to another instrument', () => {
  const data = { symbols: { eurusd: { timeframes: { '4H': payload('gold', '4H') } } } };
  assert.equal(getChartPayload(data, 'eurusd', '4H'), null);
});

test('filters foreign and out-of-range overlays', () => {
  const source = payload();
  source.harmonics.push(
    { ...source.harmonics[0], symbol: 'gold' },
    { ...source.harmonics[0], timeframe: '1H' },
    { ...source.harmonics[0], points: [{ time: 999, value: 4000, label: 'X' }] },
  );
  source.markers.push({ time: 100, symbol: 'gold', timeframe: '4H' });
  const result = getChartPayload({ symbols: { eurusd: source } }, 'eurusd', '4H');
  assert.equal(result.harmonics.length, 1);
  assert.equal(result.markers.length, 1);
  assert.ok(result.candles.every((candle) => candle.high < 2));
});

test('keeps markers from all formations instead of overwriting them', () => {
  const source = payload();
  source.harmonics[0].points.push({ time: 300, value: 1.2, label: 'D' });
  source.harmonics.push({ ...source.harmonics[0], name: 'Bat' });
  const markers = chartMarkers(source);
  assert.equal(markers.length, 9);
  assert.ok(markers.some((marker) => marker.text.startsWith('BUTTERFLY')));
  assert.ok(markers.some((marker) => marker.text.startsWith('BAT')));
});

test('legacy 4H data remains readable but other timeframes are not fabricated', () => {
  const data = { symbols: { eurusd: { candles, markers: [], harmonics: [], levels: {} } } };
  assert.equal(getChartPayload(data, 'eurusd', '4H').candles.length, 3);
  assert.equal(getChartPayload(data, 'eurusd', '1H'), null);
  assert.equal(getChartPayload(data, 'eurusd', '1D'), null);
});
test('terminal and legacy historical signals are not presented as opportunities', () => {
  assert.equal(currentDecision({ decision: 'LONG', signal_status: 'TAKE_PROFIT' }), 'BRAK');
  assert.equal(currentDecision({ decision: 'LONG', harmonic: { lifecycle: 'historical' } }), 'BRAK');
  assert.equal(currentDecision({ decision: 'SHORT', signal_status: 'PENDING', can_enter: true }), 'SHORT');
});

test('price formatting rounds only presentation values', () => {
  assert.equal(formatPrice(3555.3999), '3555');
  assert.equal(formatPrice(3502.29987), '3502');
  assert.equal(formatPrice(null), '—');
});

test('terminal chart signals do not retain transaction levels', () => {
  const source = { ...payload(), signal_status: 'STOP_LOSS' };
  const result = getChartPayload({ symbols: { eurusd: source } }, 'eurusd', '4H');
  assert.deepEqual(result.levels, {});
});

test('harmonics source: panel receives same geometry as chart from ohlc.json', () => {
  const usdpln4h = {
    symbol: 'usdpln', timeframe: '4H',
    candles: [
      { time: 100, open: 1, high: 1.2, low: 0.9, close: 1.1 },
      { time: 200, open: 1.1, high: 1.3, low: 1, close: 1.2 },
      { time: 250, open: 1.2, high: 1.4, low: 1.1, close: 1.3 },
      { time: 300, open: 1.3, high: 1.5, low: 1.2, close: 1.4 },
      { time: 350, open: 1.4, high: 1.6, low: 1.3, close: 1.5 },
    ],
    harmonics: [{
      name: 'Butterfly', symbol: 'usdpln', timeframe: '4H', direction: 'bullish',
      lifecycle: 'forming', status: 'forming',
      points: [
        { time: 100, value: 4.0573, label: 'X' },
        { time: 200, value: 4.1020, label: 'A' },
        { time: 250, value: 4.0655, label: 'B' },
        { time: 300, value: 4.0891, label: 'C' },
        { time: 350, value: 4.0374, label: 'D?' },
      ],
    }],
    levels: { entry: null, stop: null, target: null }, levels_timeframe: '4H',
  };
  const data = { symbols: { usdpln: { timeframes: { '4H': usdpln4h } } } };
  const result = getChartPayload(data, 'usdpln', '4H');
  assert.equal(result.harmonics.length, 1);
  assert.equal(result.harmonics[0].name, 'Butterfly');
  assert.equal(result.harmonics[0].timeframe, '4H');
  assert.equal(result.harmonics[0].points.length, 5);
  assert.deepEqual(result.harmonics[0].points.map(p => p.label), ['X', 'A', 'B', 'C', 'D?']);
});

test('harmony with empty points is not rendered as complete geometry', () => {
  const source = {
    symbol: 'eurusd', timeframe: '4H', candles,
    harmonics: [{
      name: 'Bat', symbol: 'eurusd', timeframe: '4H', direction: 'bearish',
      lifecycle: 'forming', status: 'forming',
      points: [],
    }],
    levels: { entry: null, stop: null, target: null }, levels_timeframe: '4H',
  };
  const data = { symbols: { eurusd: { timeframes: { '4H': source } } } };
  const result = getChartPayload(data, 'eurusd', '4H');
  assert.equal(result.harmonics.length, 0);
});

test('harmonics with lifecycle outside forming/active is not shown', () => {
  const source = {
    symbol: 'eurusd', timeframe: '4H', candles,
    harmonics: [
      { ...payload().harmonics[0], lifecycle: 'completed', status: 'completed' },
      { ...payload().harmonics[0], lifecycle: 'expired', status: 'expired' },
      { ...payload().harmonics[0], lifecycle: 'forming', status: 'forming' },
    ],
    levels: { entry: null, stop: null, target: null }, levels_timeframe: '4H',
  };
  const data = { symbols: { eurusd: { timeframes: { '4H': source } } } };
  const result = getChartPayload(data, 'eurusd', '4H');
  assert.equal(result.harmonics.length, 1);
  assert.equal(result.harmonics[0].lifecycle, 'forming');
});

test('missing harmonics does not cause rendering error', () => {
  const source = {
    symbol: 'eurusd', timeframe: '4H', candles,
    harmonics: [],
    levels: { entry: null, stop: null, target: null }, levels_timeframe: '4H',
  };
  const data = { symbols: { eurusd: { timeframes: { '4H': source } } } };
  const result = getChartPayload(data, 'eurusd', '4H');
  assert.equal(result.harmonics.length, 0);
  assert.ok(Array.isArray(result.harmonics));
});

function extractLastClosedCandle(instrument, timeframe = '4H') {
  if (!instrument) return null;
  const tfKey = timeframe === '1D' ? '1D' : timeframe;
  const tfData = instrument?.timeframes?.[tfKey]
    || (timeframe === '1D' ? instrument?.timeframes?.Daily : null)
    || {};
  return tfData.last_closed_candle || null;
}

test('extracts last_closed_candle from instrument timeframes', () => {
  const lcc = {
    is_closed: true, symbol: 'w20', timeframe: '4H',
    open: 4000, high: 4050, low: 3950, close: 4030,
    body: 30, upper_wick: 20, lower_wick: 10, range: 100,
    body_pct: 0.3, body_direction: 'bullish', body_class: 'medium',
    upper_wick_class: 'short', lower_wick_class: 'short',
    close_location: 'upper', close_position: 0.8,
    closed_at: '2026-11-26T16:00:00Z',
    description: 'Świeca wzrostowa z średnim korpusem.',
  };
  const instrument = {
    symbol: 'w20',
    timeframes: { '4H': { last_closed_candle: lcc } },
  };
  assert.deepEqual(extractLastClosedCandle(instrument, '4H'), lcc);
});

test('returns null when instrument is null', () => {
  assert.equal(extractLastClosedCandle(null, '4H'), null);
});

test('returns null when last_closed_candle is missing', () => {
  const instrument = { symbol: 'w20', timeframes: { '4H': {} } };
  assert.equal(extractLastClosedCandle(instrument, '4H'), null);
});

test('returns null when timeframe data is missing', () => {
  const instrument = { symbol: 'w20', timeframes: {} };
  assert.equal(extractLastClosedCandle(instrument, '4H'), null);
});

test('handles null and invalid numeric values in candle', () => {
  const lcc = {
    is_closed: true, symbol: 'w20', timeframe: '4H',
    open: null, high: NaN, low: undefined, close: 'invalid',
    body: null, upper_wick: null, lower_wick: null, range: null,
    body_pct: null, body_direction: 'unknown', body_class: null,
    upper_wick_class: null, lower_wick_class: null,
    close_location: null, close_position: null,
    closed_at: null, description: null,
  };
  const instrument = { symbol: 'w20', timeframes: { '4H': { last_closed_candle: lcc } } };
  const extracted = extractLastClosedCandle(instrument, '4H');
  assert.equal(extracted.is_closed, true);
  assert.equal(extracted.open, null);
  assert.equal(extracted.body_direction, 'unknown');
});

test('supports 1H, 4H and 1D timeframe keys', () => {
  const lcc4h = { is_closed: true, timeframe: '4H', close: 100 };
  const lcc1h = { is_closed: true, timeframe: '1H', close: 101 };
  const lcc1d = { is_closed: true, timeframe: '1D', close: 102 };
  const instrument = {
    symbol: 'w20',
    timeframes: {
      '4H': { last_closed_candle: lcc4h },
      '1H': { last_closed_candle: lcc1h },
      Daily: { last_closed_candle: lcc1d },
    },
  };
  assert.equal(extractLastClosedCandle(instrument, '4H'), lcc4h);
  assert.equal(extractLastClosedCandle(instrument, '1H'), lcc1h);
  assert.equal(extractLastClosedCandle(instrument, '1D'), lcc1d);
});

// --- ETAP 13E: testy candlePredictionMarkers ---

const t1 = Math.floor(Date.parse('2026-11-25T10:00:00Z') / 1000);
const t2 = Math.floor(Date.parse('2026-11-25T14:00:00Z') / 1000);
const t3 = Math.floor(Date.parse('2026-11-25T18:00:00Z') / 1000);
const t4 = Math.floor(Date.parse('2026-11-25T22:00:00Z') / 1000);
const t5 = Math.floor(Date.parse('2026-11-26T02:00:00Z') / 1000);

const chartTimes = new Set([t1, t2, t3, t4, t5]);

function partial(symbol, tf, status, dir, candles, detectedAt, prediction, total) {
  return {
    pattern: 'three_white_soldiers',
    symbol,
    timeframe: tf,
    direction: dir,
    progress: `${candles.length}/${total ?? 3}`,
    recognized: candles.length,
    total: total ?? 3,
    status,
    candles: candles.map((c, i) => ({ ...c, role: i + 1 })),
    detected_at: detectedAt,
    missing_element: 'brak',
    expected_next: { direction: dir },
    prediction: prediction || {},
    invalidation_level: prediction?.invalidation_level ?? null,
  };
}

const bullishCandles = [
  { time: '2026-11-25T10:00:00Z', open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
  { time: '2026-11-25T14:00:00Z', open: 1.05, high: 1.15, low: 1.0, close: 1.1 },
];

test('candlePredictionMarkers: wszystkie 8 rodzin formacji', () => {
  const families = [
    'three_white_soldiers', 'three_black_crows', 'morning_star',
    'morning_doji_star', 'evening_star', 'evening_doji_star',
    'rising_three_methods', 'falling_three_methods',
  ];
  for (const pattern of families) {
    const data = {
      symbols: {
        eurusd: {
          '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', { pattern })],
        },
      },
    };
    const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
    assert.ok(result.markers.length > 0, `rodzina ${pattern}: brak markerów`);
    assert.equal(result.markers[0].type, 'recognized');
  }
});

test('candlePredictionMarkers: etapy 1/3, 2/3, 1/5, 2/5, 3/5, 4/5', () => {
  const cases = [
    { progress: '1/3', recognized: 1, total: 3, candles: [bullishCandles[0]] },
    { progress: '2/3', recognized: 2, total: 3, candles: bullishCandles },
    { progress: '1/5', recognized: 1, total: 5, candles: [bullishCandles[0]] },
    { progress: '2/5', recognized: 2, total: 5, candles: bullishCandles },
    { progress: '3/5', recognized: 3, total: 5, candles: [...bullishCandles, { time: '2026-11-25T18:00:00Z', open: 1.1, high: 1.2, low: 1.05, close: 1.15 }] },
    { progress: '4/5', recognized: 4, total: 5, candles: [...bullishCandles, { time: '2026-11-25T18:00:00Z', open: 1.1, high: 1.2, low: 1.05, close: 1.15 }, { time: '2026-11-25T22:00:00Z', open: 1.15, high: 1.25, low: 1.1, close: 1.2 }] },
  ];
  for (const c of cases) {
    const data = {
      symbols: {
        eurusd: {
          '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', c.candles, '2026-11-25T15:00:00Z', {}, c.total)],
        },
      },
    };
    const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
    assert.equal(result.markers.length, c.recognized, `etap ${c.progress}: oczekiwano ${c.recognized} markerów`);
    result.markers.forEach((m, i) => {
      assert.equal(m.text, `${i + 1}/${c.total}`, `etap ${c.progress}: rola świecy ${i + 1}`);
    });
  }
});

test('candlePredictionMarkers: poprawne markery rozpoznanych świec', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 2);
  result.markers.forEach((m, i) => {
    assert.equal(m.time, [t1, t2][i]);
    assert.equal(m.shape, 'square');
    assert.equal(m.color, '#35d07f');
    assert.ok(m.text.includes('/3'));
  });
});

test('candlePredictionMarkers: odrębne oznaczenie brakującego elementu', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {
          expected_direction: 'bullish',
          expected_geometry: { required: 'duży korpus wzrostowy, zamknięcie powyżej poprzedniego' },
        })],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.ok(result.missingElement, 'powinien istnieć oznaczenie brakującego elementu');
  assert.equal(result.missingElement.shape, 'triangle');
  assert.equal(result.missingElement.color, '#fbbf24');
  assert.equal(result.missingElement.text, 'OCZEKIWANA NASTĘPNA ŚWIECA');
  assert.equal(result.missingElement.expectedDirection, 'bullish');
  assert.equal(result.missingElement.geometryText, 'duży korpus wzrostowy, zamknięcie powyżej poprzedniego');
  assert.equal(result.missingElement.type, 'missing');
  result.markers.forEach((m) => {
    assert.notEqual(m.shape, result.missingElement.shape);
  });
});

test('candlePredictionMarkers: brak przyszłych timestampów', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', [
          { time: '2099-01-01T00:00:00Z', open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
        ], '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 0, 'markera z przyszłego czasu nie powinno być');
  assert.equal(result.missingElement, null, 'oznaczenie brakującego elementu z przyszłego czasu nie powinno istnieć');
});

test('candlePredictionMarkers: brak użycia bar_index do mapowania', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', [
          { time: '2026-11-25T10:00:00Z', bar: 999, open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
        ], '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 1);
  assert.equal(result.markers[0].time, t1, 'czas powinien pochodzić z candle[].time, nie z bar_index');
});

test('candlePredictionMarkers: brak zgodności czasu — pominięcie markera', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', [
          { time: '2026-11-30T10:00:00Z', open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
        ], '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 0, 'marker dla czasu nieistniejącego na wykresie powinien zostać pominięty');
});

test('candlePredictionMarkers: nieprawidłowy ISO — bez błędu aplikacji', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', [
          { time: 'nieprawidłowa-data', open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
          { time: '', open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
          { time: null, open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
        ], '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  assert.doesNotThrow(() => {
    const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
    assert.equal(result.markers.length, 0);
  });
});

test('candlePredictionMarkers: null i puste dane — puste wyniki', () => {
  assert.deepEqual(candlePredictionMarkers(null, 'eurusd', '4H', chartTimes), {
    markers: [],
    missingElement: null,
    levels: { confirmationThreshold: null, invalidationLevel: null },
  });
  assert.deepEqual(candlePredictionMarkers({}, 'eurusd', '4H', chartTimes), {
    markers: [],
    missingElement: null,
    levels: { confirmationThreshold: null, invalidationLevel: null },
  });
  assert.deepEqual(candlePredictionMarkers({ symbols: {} }, 'eurusd', '4H', chartTimes), {
    markers: [],
    missingElement: null,
    levels: { confirmationThreshold: null, invalidationLevel: null },
  });
});

test('candlePredictionMarkers: filtrowanie symbolu i interwału', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {})],
        '1H': [partial('eurusd', '1H', 'FORMING', 'bearish', [
          { time: '2026-11-30T10:00:00Z', open: 1.0, high: 1.1, low: 0.9, close: 0.95 },
        ], '2026-11-25T15:00:00Z', {})],
      },
      gbpjpy: {
        '4H': [partial('gbpjpy', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  const r1 = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(r1.markers.length, 2);
  const r2 = candlePredictionMarkers(data, 'eurusd', '1H', chartTimes);
  assert.equal(r2.markers.length, 0, 'świeca 1H nie jest na wykresie 4H — brak markerów');
  const r3 = candlePredictionMarkers(data, 'gbpjpy', '4H', chartTimes);
  assert.equal(r3.markers.length, 2);
});

test('candlePredictionMarkers: pomijanie CONFIRMED, INVALIDATED, EXPIRED', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [
          partial('eurusd', '4H', 'CONFIRMED', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {}),
          partial('eurusd', '4H', 'INVALIDATED', 'bearish', bullishCandles, '2026-11-25T14:00:00Z', {}),
          partial('eurusd', '4H', 'EXPIRED', 'bullish', bullishCandles, '2026-11-25T13:00:00Z', {}),
          partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {}),
        ],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 2, 'tylko FORMING powinien generować markery');
});

test('candlePredictionMarkers: poprawne sortowanie najnowszej formacji', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [
          partial('eurusd', '4H', 'FORMING', 'bullish', [
            { time: '2026-11-25T10:00:00Z', open: 1.0, high: 1.1, low: 0.9, close: 1.05 },
          ], '2026-11-25T10:00:00Z', {}),
          partial('eurusd', '4H', 'FORMING', 'bullish', [
            { time: '2026-11-25T14:00:00Z', open: 1.05, high: 1.15, low: 1.0, close: 1.1 },
          ], '2026-11-25T16:00:00Z', {}),
        ],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 1);
  assert.equal(result.markers[0].time, t2, 'powinna zostać wybrana najnowsza formacja');
});

test('candlePredictionMarkers: kilka równocześnie nieukończonych formacji', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [
          partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {}),
          partial('eurusd', '4H', 'CANDIDATE', 'bearish', [
            { time: '2026-11-25T10:00:00Z', open: 1.0, high: 1.1, low: 0.9, close: 0.95 },
          ], '2026-11-25T15:30:00Z', {}),
        ],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.markers.length, 2, 'oba FORMING i CANDIDATE powinny być uwzględnione');
  assert.ok(result.markers.every((m) => m.type === 'recognized'));
});

test('candlePredictionMarkers: confirmation_threshold = null — brak linii', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {
          confirmation_threshold: null,
          invalidation_level: 1.1,
        })],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.levels.confirmationThreshold, null);
  assert.equal(result.levels.invalidationLevel, 1.1);
});

test('candlePredictionMarkers: invalidation_level = null — brak linii', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {
          confirmation_threshold: 1.2,
          invalidation_level: null,
        })],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.levels.confirmationThreshold, 1.2);
  assert.equal(result.levels.invalidationLevel, null);
});

test('candlePredictionMarkers: niepoprawna liczba — brak linii', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {
          confirmation_threshold: 'nie-liczba',
          invalidation_level: Infinity,
        })],
      },
    },
  };
  const result = candlePredictionMarkers(data, 'eurusd', '4H', chartTimes);
  assert.equal(result.levels.confirmationThreshold, null, 'niepoprawna liczba powinna dać null');
  assert.equal(result.levels.invalidationLevel, null, 'Infinity powinien dać null');
});

test('candlePredictionMarkers: scalanie z chartMarkers — zachowanie markerów harmonicznych', () => {
  const payload = {
    symbol: 'eurusd',
    timeframe: '4H',
    candles: [{ time: t1, open: 1, high: 1.1, low: 0.9, close: 1.05 }],
    markers: [{ time: t1, symbol: 'eurusd', timeframe: '4H', text: 'Hammer', shape: 'circle' }],
    harmonics: [{
      name: 'Butterfly', symbol: 'eurusd', timeframe: '4H', direction: 'bullish', status: 'completed',
      points: [{ time: t1, value: 1, label: 'D' }],
    }],
  };
  const existingMarkers = chartMarkers(payload);
  assert.ok(existingMarkers.some((m) => m.text === 'Hammer'), 'markery OHC powinny zostać zachowane');
  assert.ok(existingMarkers.some((m) => m.text.startsWith('BUTTERFLY')), 'markery harmoniczne powinny zostać zachowane');

  const candlePartials = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {})],
      },
    },
  };
  const prediction = candlePredictionMarkers(candlePartials, 'eurusd', '4H', chartTimes);
  const merged = [...existingMarkers, ...prediction.markers];
  if (prediction.missingElement) merged.push(prediction.missingElement);
  assert.ok(merged.some((m) => m.text === 'Hammer'), 'markery OHC po scaleniu');
  assert.ok(merged.some((m) => m.text.startsWith('BUTTERFLY')), 'markery harmoniczne po scaleniu');
  assert.ok(merged.some((m) => m.type === 'recognized'), 'markery predykcji po scaleniu');
});

import {
  normalizeCandlePattern,
  getCandlePatterns,
  candlePatternMarkersFromPatterns,
} from '../src/utils/market.js';

const baseTime = Math.floor(Date.parse('2026-11-25T10:00:00Z') / 1000);

function makePattern(patternId, name, direction, count, detectedAt, candleIso, extra = {}) {
  return {
    pattern_id: patternId,
    id: `${patternId}_eurusd_4H_${candleIso}`,
    pattern: patternId,
    name,
    symbol: 'eurusd',
    timeframe: '4H',
    direction_mode: direction,
    direction,
    candle_count: count,
    kind: count === 1 ? 'single' : count === 2 ? 'double' : 'multi',
    progress: count === 1 ? '1/1' : `${count}/${count}`,
    status: 'CONFIRMED',
    recognized: count,
    total: count,
    candles: [{ time: candleIso, bar: 1, open: 1, high: 1.1, low: 0.9, close: 1.05, role: 1 }],
    detected_at: detectedAt,
    bar_index: baseTime,
    missing_element: 'Formacja kompletna.',
    expected_next: { direction },
    description: `Opis ${name}`,
    confirmation_conditions: ['Warunek 1'],
    invalidation_conditions: ['Warunek 2'],
    invalidation_level: 0.9,
    next_check_on: '',
    signal: false,
    prediction: {},
    ...extra,
  };
}

const all33 = [
  'hammer', 'shooting_star', 'doji', 'inverted_hammer', 'hanging_man',
  'dragonfly_doji', 'gravestone_doji', 'spinning_top', 'marubozu',
  'bullish_engulfing', 'bearish_engulfing', 'piercing_line', 'dark_cloud_cover',
  'bullish_harami', 'bearish_harami', 'tweezer_bottom', 'tweezer_top', 'matching_low', 'kicking',
  'three_inside_up', 'three_inside_down', 'three_outside_up', 'three_outside_down',
  'three_line_strike', 'abandoned_baby',
  'three_white_soldiers', 'three_black_crows', 'morning_star', 'morning_doji_star',
  'evening_star', 'evening_doji_star', 'rising_three_methods', 'falling_three_methods',
];

const candlePatternsData = {
  schema_version: 1,
  generated_at: '2026-11-25T15:00:00Z',
  timeframes: ['1H', '4H', '1D'],
  symbols: {
    eurusd: {
      '4H': all33.map((pid, i) => makePattern(
        pid, pid.replace(/_/g, ' '), i % 2 === 0 ? 'bullish' : 'bearish',
        i < 9 ? 1 : i < 19 ? 2 : 3,
        '2026-11-25T15:00:00Z',
        '2026-11-25T10:00:00Z'
      )),
    },
    gbpjpy: {
      '4H': [makePattern('hammer', 'Hammer', 'bullish', 1, '2026-11-25T14:00:00Z', '2026-11-25T10:00:00Z')],
    },
  },
};

test('getCandlePatterns: filtruje po symbolu i interwale', () => {
  const eurusd4h = getCandlePatterns(candlePatternsData, 'eurusd', '4H');
  assert.equal(eurusd4h.length, 33);
  const gbpjpy4h = getCandlePatterns(candlePatternsData, 'gbpjpy', '4H');
  assert.equal(gbpjpy4h.length, 1);
  const eurusd1h = getCandlePatterns(candlePatternsData, 'eurusd', '1H');
  assert.equal(eurusd1h.length, 0);
  const none = getCandlePatterns(candlePatternsData, 'nonexistent', '4H');
  assert.equal(none.length, 0);
});

test('getCandlePatterns: normalizuje wszystkie 33 pattern_id', () => {
  const patterns = getCandlePatterns(candlePatternsData, 'eurusd', '4H');
  const ids = new Set(patterns.map(p => p.pattern_id));
  for (const pid of all33) {
    assert.ok(ids.has(pid), `brakuje rodziny ${pid}`);
  }
});

test('getCandlePatterns: nie tworzy sztucznego statusu ani progress dla single', () => {
  const patterns = getCandlePatterns(candlePatternsData, 'eurusd', '4H');
  const hammer = patterns.find(p => p.pattern_id === 'hammer');
  assert.equal(hammer.status, 'CONFIRMED');
test('getCandlePatterns: brakujące pola są zastępowane przez —', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [{ pattern_id: 'hammer', id: 'x', symbol: 'eurusd', timeframe: '4H' }],
      },
    },
  };
  const patterns = getCandlePatterns(data, 'eurusd', '4H');
  assert.equal(patterns[0].name, '—');
  assert.equal(patterns[0].direction, '—');
  assert.equal(patterns[0].description, '—');
  assert.equal(patterns[0].detected_at, '—');
});

test('getCandlePatterns: prediction i expected_next są zachowywane', () => {
  const extra = {
    prediction: { expected_direction: 'bullish', expected_geometry: { required: 'duży korpus' } },
    expected_next: { direction: 'bullish' },
  };
  const data = {
    symbols: {
      eurusd: {
        '4H': [makePattern('hammer', 'Hammer', 'bullish', 1, '2026-11-25T15:00:00Z', '2026-11-25T10:00:00Z', extra)],
      },
    },
  };
  const patterns = getCandlePatterns(data, 'eurusd', '4H');
  assert.equal(patterns[0].prediction.expected_direction, 'bullish');
  assert.equal(patterns[0].expected_next.direction, 'bullish');
});

test('candlePatternMarkersFromPatterns: wybiera markery osobno dla każdej rodziny', () => {
  const markers = candlePatternMarkersFromPatterns(candlePatternsData, 'eurusd', '4H', chartTimes);
  assert.equal(markers.length, 33 - 8, 'osiem delegowanych nie powinno mieć markerów');
  const names = markers.map(m => m.text).sort();
  assert.ok(names.some(n => n.includes('hammer')), 'hammer powinien mieć markera');
  assert.ok(names.some(n => n.includes('doji')), 'doji powinien mieć markera');
});
  assert.equal(hammer.progress, '1/1');
test('candlePatternMarkersFromPatterns: nie tworzy markerów dla ośmiu delegowanych', () => {
  const delegated = ['three_white_soldiers', 'three_black_crows', 'morning_star', 'morning_doji_star',
    'evening_star', 'evening_doji_star', 'rising_three_methods', 'falling_three_methods'];
  const markers = candlePatternMarkersFromPatterns(candlePatternsData, 'eurusd', '4H', chartTimes);
  for (const pid of delegated) {
    assert.ok(!markers.some(m => m.text.includes(pid.replace(/_/g, ' '))), `${pid} nie powinien mieć markera`);
  }
});

test('candlePatternMarkersFromPatterns: pomija markery bez prawidłowego czasu', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [makePattern('hammer', 'Hammer', 'bullish', 1, '2026-11-25T15:00:00Z', 'nieprawidłowa-data')],
      },
    },
  };
  const markers = candlePatternMarkersFromPatterns(data, 'eurusd', '4H', chartTimes);
  assert.equal(markers.length, 0);
});

test('candlePatternMarkersFromPatterns: pomija markery których czasu nie ma na wykresie', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [makePattern('hammer', 'Hammer', 'bullish', 1, '2026-11-25T15:00:00Z', '2099-01-01T00:00:00Z')],
      },
    },
  };
  const markers = candlePatternMarkersFromPatterns(data, 'eurusd', '4H', chartTimes);
  assert.equal(markers.length, 0);
});

test('candlePatternMarkersFromPatterns: nie używa bar_index jako czasu', () => {
  const data = {
    symbols: {
      eurusd: {
        '4H': [makePattern('hammer', 'Hammer', 'bullish', 1, '2026-11-25T15:00:00Z', '2026-11-25T10:00:00Z')],
      },
    },
  };
  const markers = candlePatternMarkersFromPatterns(data, 'eurusd', '4H', chartTimes);
  assert.equal(markers.length, 1);
  assert.equal(markers[0].time, baseTime, 'czas powinien pochodzić z candle[].time, nie z bar_index');
});
test('candlePatternMarkersFromPatterns: nie modyfikuje danych wejściowych', () => {
  const before = JSON.stringify(candlePatternsData);
  candlePatternMarkersFromPatterns(candlePatternsData, 'eurusd', '4H', chartTimes);
  const after = JSON.stringify(candlePatternsData);
  assert.equal(before, after);
});

test('candlePatternMarkersFromPatterns: null i puste dane', () => {
  assert.deepEqual(candlePatternMarkersFromPatterns(null, 'eurusd', '4H', chartTimes), []);
  assert.deepEqual(candlePatternMarkersFromPatterns({}, 'eurusd', '4H', chartTimes), []);
  assert.deepEqual(candlePatternMarkersFromPatterns({ symbols: {} }, 'eurusd', '4H', chartTimes), []);
});

test('candlePatternMarkersFromPatterns: nie nadpisuje istniejących grup markerów', () => {
  const markers = candlePatternMarkersFromPatterns(candlePatternsData, 'eurusd', '4H', chartTimes);
  assert.ok(markers.every(m => m.type === 'candle_pattern'), 'wszystkie markery powinny mieć typ candle_pattern');
});

// --- ETAP 15A.2: testy klasycznych formacji na wykresie ---

const classicPatternRecord = {
  id: 'test-double-top-001',
  symbol: 'w20',
  timeframe: '4H',
  type: 'double_top',
  subtype: 'reversal',
  direction: 'bearish',
  status: 'POTWIERDZONA',
  boundary: { upper: 4100, lower: 3900 },
  breakout_level: 3900,
  retest_level: 3900,
  measured_move: 200,
  trendlines: [
    { role: 'resistance', points: [{ time: 100, value: 4100 }, { time: 200, value: 4100 }] },
    { role: 'neckline', points: [{ time: 150, value: 3900 }, { time: 200, value: 3900 }] },
  ],
  pivots: [{ role: 'high', time: '2026-01-01T10:00:00Z', price: 4100, bar: 0 }],
};

function classicDataFor(symbol, tfPatterns) {
  return {
    schema_version: 2,
    timeframe: '4H',
    updated: '2026-11-27T03:47:12Z',
    timeframes: {
      '4H': {
        updated: '2026-11-27T03:47:12Z',
        symbols: { [symbol]: tfPatterns },
      },
      '1H': {
        updated: '2026-11-27T03:47:12Z',
        symbols: { [symbol]: [] },
      },
    },
    symbols: { [symbol]: [{ type: 'should_not_be_used' }] },
  };
}

const ohlcW20 = {
  symbols: {
    w20: {
      timeframes: {
        '4H': {
          symbol: 'w20',
          timeframe: '4H',
          candles: [
            { time: 100, open: 4000, high: 4100, low: 3950, close: 4050 },
            { time: 200, open: 4050, high: 4150, low: 4000, close: 4100 },
            { time: 300, open: 4100, high: 4200, low: 4050, close: 4150 },
          ],
        },
      },
    },
  },
};

test('klasyczne formacje z timeframes[4H].symbols[w20] trafiają do payloadu', () => {
  const cd = classicDataFor('w20', [classicPatternRecord]);
  const result = getChartPayload(ohlcW20, [], 'w20', '4H', cd);
  assert.ok(result, 'payload nie powinien być null');
  assert.equal(result.classic_patterns.length, 1);
  assert.equal(result.classic_patterns[0].id, 'test-double-top-001');
  assert.equal(result.classic_patterns[0].symbol, 'w20');
  assert.equal(result.classic_patterns[0].timeframe, '4H');
});

test('klasyczne formacje w20 nie trafiają do payloadu us500', () => {
  const cd = classicDataFor('w20', [classicPatternRecord]);
  const result = getChartPayload(ohlcW20, [], 'us500', '4H', cd);
  assert.ok(result === null || result.classic_patterns.length === 0);
});

test('klasyczne formacje z 4H nie trafiają do payloadu 1H', () => {
  const cd = classicDataFor('w20', [classicPatternRecord]);
  const ohlcWith1H = {
    symbols: {
      w20: {
        timeframes: {
          '4H': {
            symbol: 'w20', timeframe: '4H',
            candles: [
              { time: 100, open: 4000, high: 4100, low: 3950, close: 4050 },
              { time: 200, open: 4050, high: 4150, low: 4000, close: 4100 },
            ],
          },
          '1H': {
            symbol: 'w20', timeframe: '1H',
            candles: [
              { time: 1000, open: 4000, high: 4100, low: 3950, close: 4050 },
              { time: 2000, open: 4050, high: 4150, low: 4000, close: 4100 },
            ],
          },
        },
      },
    },
  };
  const result = getChartPayload(ohlcWith1H, [], 'w20', '1H', cd);
  assert.ok(result, 'payload 1H nie powinien być null');
  assert.equal(result.classic_patterns.length, 0, 'formacje 4H nie powinny pojawić się na wykresie 1H');
});

test('brak danych klasycznych nie powoduje błędu i daje pustą tablicę', () => {
  const result = getChartPayload(ohlcW20, [], 'w20', '4H', null);
  assert.ok(result);
  assert.deepEqual(result.classic_patterns, []);
});

test('niepoprawna struktura classicData jest bezpiecznie obsługiwana', () => {
  const result = getChartPayload(ohlcW20, [], 'w20', '4H', { not_a_timeframe_structure: true });
  assert.ok(result);
  assert.deepEqual(result.classic_patterns, []);
});

test('puste timeframes w classicData jest bezpiecznie obsługiwane', () => {
  const cd = { schema_version: 2, timeframes: {} };
  const result = getChartPayload(ohlcW20, [], 'w20', '4H', cd);
  assert.ok(result);
  assert.deepEqual(result.classic_patterns, []);
});

test('rekordy klasycznych formacji zachowują pola potrzebne do rysowania', () => {
  const cd = classicDataFor('w20', [classicPatternRecord]);
  const result = getChartPayload(ohlcW20, [], 'w20', '4H', cd);
  assert.ok(result);
  const p = result.classic_patterns[0];
  assert.equal(p.status, 'POTWIERDZONA');
  assert.equal(p.direction, 'bearish');
  assert.ok(Array.isArray(p.trendlines));
  assert.equal(p.trendlines.length, 2);
  assert.ok(p.trendlines[0].points.every(pt => Number.isFinite(pt.time) && Number.isFinite(pt.value)));
  assert.equal(p.boundary.upper, 4100);
  assert.equal(p.boundary.lower, 3900);
  assert.equal(p.breakout_level, 3900);
  assert.equal(p.retest_level, 3900);
});

// --- ETAP D2: testy dedupMarkers ---

test('dedupMarkers: usuwa dokładne duplikaty (ten sam czas, pozycja, tekst, typ, kształt)', () => {
  const m = { time: 100, position: 'belowBar', text: 'Hammer · bullish', type: 'candle_pattern', shape: 'circle' };
  const result = dedupMarkers([m, m, m]);
  assert.equal(result.length, 1);
  assert.deepEqual(result[0], m);
});

test('dedupMarkers: zachowuje różne formacje w tym samym czasie (inny tekst)', () => {
  const a = { time: 100, position: 'belowBar', text: 'Hammer · bullish', type: 'candle_pattern', shape: 'circle' };
  const b = { time: 100, position: 'belowBar', text: 'Doji · neutral', type: 'candle_pattern', shape: 'circle' };
  const result = dedupMarkers([a, b]);
  assert.equal(result.length, 2);
  assert.ok(result.some((x) => x.text === 'Hammer · bullish'));
  assert.ok(result.some((x) => x.text === 'Doji · neutral'));
});

test('dedupMarkers: zachowuje ten sam tekst w innym czasie', () => {
  const a = { time: 100, position: 'belowBar', text: 'Hammer · bullish', type: 'candle_pattern', shape: 'circle' };
  const b = { time: 200, position: 'belowBar', text: 'Hammer · bullish', type: 'candle_pattern', shape: 'circle' };
  const result = dedupMarkers([a, b]);
  assert.equal(result.length, 2);
});

test('dedupMarkers: rozróżnia różne typy w tym samym czasie i tej samej pozycji', () => {
  const a = { time: 100, position: 'belowBar', text: 'X', type: 'harmonic', shape: 'circle' };
  const b = { time: 100, position: 'belowBar', text: 'X', type: 'recognized', shape: 'square' };
  const result = dedupMarkers([a, b]);
  assert.equal(result.length, 2);
});

test('dedupMarkers: rozróżnia różne kształty w tym samym czasie i tej samej pozycji', () => {
  const a = { time: 100, position: 'belowBar', text: 'X', type: 'recognized', shape: 'square' };
  const b = { time: 100, position: 'belowBar', text: 'X', type: 'missing', shape: 'triangle' };
  const result = dedupMarkers([a, b]);
  assert.equal(result.length, 2);
});

test('dedupMarkers: pomija nieobiekty (null, undefined, stringi)', () => {
  const m = { time: 100, position: 'belowBar', text: 'Hammer', type: 'candle_pattern', shape: 'circle' };
  const result = dedupMarkers([m, null, undefined, 'tekst', 42, m]);
  assert.equal(result.length, 1);
  assert.deepEqual(result[0], m);
});

test('dedupMarkers: pusta tablica zwraca pustą tablicę', () => {
  assert.deepEqual(dedupMarkers([]), []);
});

test('dedupMarkers: null i undefined zwracają pustą tablicę', () => {
  assert.deepEqual(dedupMarkers(null), []);
  assert.deepEqual(dedupMarkers(undefined), []);
});

test('dedupMarkers: scalanie markerów z różnych źródeł — duplikaty między źródłami są usuwane', () => {
  const ohlc = { time: 100, position: 'belowBar', text: 'Hammer · bullish', shape: 'circle' };
  const pattern = { time: 100, position: 'belowBar', text: 'Hammer · bullish', type: 'candle_pattern', shape: 'circle' };
  const harmonic = { time: 100, position: 'belowBar', text: 'D', type: 'harmonic', shape: 'circle' };
  const prediction = { time: 100, position: 'belowBar', text: '1/3', type: 'recognized', shape: 'square' };
  const result = dedupMarkers([ohlc, pattern, harmonic, prediction]);
  // ohlc i pattern to ten sam marker (takie same time, position, text, shape) — zostaje jeden
  // harmonic i prediction mają inny text — zostają
  assert.equal(result.length, 3);
});

test('dedupMarkers: nie usuwa różnych formacji świecowych w tym samym czasie', () => {
  const hammer = { time: 100, position: 'belowBar', text: 'Hammer · bullish', type: 'candle_pattern', shape: 'circle' };
  const doji = { time: 100, position: 'belowBar', text: 'Doji · neutral', type: 'candle_pattern', shape: 'circle' };
  const engulfing = { time: 100, position: 'belowBar', text: 'Bullish Engulfing · bullish', type: 'candle_pattern', shape: 'circle' };
  const result = dedupMarkers([hammer, doji, engulfing]);
  assert.equal(result.length, 3);
});

test('klasyczne formacje z innego interwału w timeframes nie wyciekają do bieżącego', () => {
  const cd = {
    schema_version: 2,
    timeframe: '4H',
    updated: '2026-11-27T03:47:12Z',
    timeframes: {
      '1H': {
        updated: '2026-11-27T03:47:12Z',
        symbols: { w20: [classicPatternRecord] },
      },
      '4H': {
        updated: '2026-11-27T03:47:12Z',
        symbols: { w20: [] },
      },
    },
    symbols: {},
  };
  const result = getChartPayload(ohlcW20, [], 'w20', '4H', cd);
  assert.ok(result);
  assert.equal(result.classic_patterns.length, 0, 'formacje 1H nie powinny pojawić się na wykresie 4H');
});

// --- ETAP D3: testy izolacji danych między 11 instrumentami ---

const ALL_SYMBOLS = ['w20', 'us500', 'gold', 'silver', 'eurpln', 'eurusd', 'usdpln', 'usdjpy', 'copper', 'eu50', 'uk100'];

function makeOhlcForSymbol(symbol, candles, markers = [], harmonics = [], levels = {}) {
  return {
    symbols: {
      [symbol]: {
        symbol,
        timeframe: '4H',
        candles,
        markers,
        harmonics,
        levels,
        levels_timeframe: '4H',
        signal_status: null,
        decision: 'LONG',
        confidence: 75,
        entry: 100,
        stop: 95,
        target: 110,
        rr: 3,
        sr_zones: [],
        sr_zones_timeframe: '4H',
        sr_zones_current_price: 100,
      },
    },
  };
}

function makeStatusForSymbol(symbol, decision = 'LONG', confidence = 75, signal_status = null) {
  return [{
    symbol,
    name: symbol.toUpperCase(),
    decision,
    confidence,
    signal_status,
    can_enter: true,
    entry_readiness: {
      symbol,
      main_timeframe: '4H',
      direction: decision,
      readiness_pct: confidence,
      stage: 'OBSERWUJ',
      setup_status: 'AKTYWNY',
      entry_allowed: true,
      entry: 100,
      stop: 95,
      target: 110,
      rr: 3,
      invalidation_level: 95,
      next_check_time: null,
      data_as_of: '2026-11-25T15:00:00Z',
      generated_at: '2026-11-25T15:00:00Z',
      blockers: [],
      missing: [],
      scores: {},
    },
    timeframe_alignment: {
      '1D': { available: true, bias: decision, status: 'main', confidence: 75 },
      '4H': { available: true, bias: decision, status: 'main', confidence: 75 },
      '1H': { available: true, bias: decision, status: 'confirms', confidence: 75 },
    },
    timeframes: {
      '4H': {
        symbol,
        timeframe: '4H',
        candles: [
          { time: 100, open: 100, high: 110, low: 95, close: 105 },
          { time: 200, open: 105, high: 115, low: 100, close: 110 },
        ],
        harmonics: [],
        markers: [],
        levels: { entry: 100, stop: 95, target: 110 },
        levels_timeframe: '4H',
        sr_zones: [],
        sr_zones_timeframe: '4H',
        sr_zones_current_price: 100,
        last_closed_candle: {
          time: 200, open: 105, high: 115, low: 100, close: 110,
          body_direction: 'bullish', body_class: 'medium',
          upper_wick_class: 'short', lower_wick_class: 'short',
          close_location: 'upper', close_position: 0.8,
          closed_at: '2026-11-25T15:00:00Z',
          description: 'Test candle',
        },
      },
    },
  }];
}

function makeCandlePartialsForSymbol(symbol, patterns = []) {
  return {
    symbols: {
      [symbol]: {
        '4H': patterns,
      },
    },
  };
}

function makeCandlePatternsForSymbol(symbol, patterns = []) {
  return {
    symbols: {
      [symbol]: {
        '4H': patterns,
      },
    },
  };
}

test('D3: getChartPayload izoluje dane per symbol — W20 nie zawiera danych GOLD', () => {
  const w20Candles = [{ time: 100, open: 4000, high: 4100, low: 3950, close: 4050 }];
  const goldCandles = [{ time: 100, open: 3500, high: 3550, low: 3450, close: 3520 }];
  const ohlc = {
    symbols: {
      w20: { symbol: 'w20', timeframe: '4H', candles: w20Candles, markers: [], harmonics: [], levels: {}, signal_status: null },
      gold: { symbol: 'gold', timeframe: '4H', candles: goldCandles, markers: [], harmonics: [], levels: {}, signal_status: null },
    },
  };
  const w20Result = getChartPayload(ohlc, [], 'w20', '4H', null);
  const goldResult = getChartPayload(ohlc, [], 'gold', '4H', null);
  assert.ok(w20Result);
  assert.ok(goldResult);
  assert.equal(w20Result.candles[0].close, 4050);
  assert.equal(goldResult.candles[0].close, 3520);
  assert.notEqual(w20Result.candles[0].close, goldResult.candles[0].close);
});

test('D3: getChartPayload zwraca null dla nieznanego symbolu', () => {
  const ohlc = { symbols: { w20: { symbol: 'w20', timeframe: '4H', candles: [], markers: [], harmonics: [], levels: {}, signal_status: null } } };
  assert.equal(getChartPayload(ohlc, [], 'nonexistent', '4H', null), null);
  assert.equal(getChartPayload(ohlc, [], '', '4H', null), null);
});

test('D3: markery nie wyciekają między instrumentami (OHLC markers)', () => {
  const ohlc = {
    symbols: {
      w20: {
        symbol: 'w20', timeframe: '4H',
        candles: [{ time: 100, open: 1, high: 2, low: 0.5, close: 1.5 }],
        markers: [{ time: 100, symbol: 'w20', timeframe: '4H', shape: 'square', text: 'W20 Formation' }],
        harmonics: [], levels: {}, signal_status: null,
      },
      gold: {
        symbol: 'gold', timeframe: '4H',
        candles: [{ time: 100, open: 1, high: 2, low: 0.5, close: 1.5 }],
        markers: [{ time: 100, symbol: 'gold', timeframe: '4H', shape: 'square', text: 'GOLD Formation' }],
        harmonics: [], levels: {}, signal_status: null,
      },
    },
  };
  const w20Result = getChartPayload(ohlc, [], 'w20', '4H', null);
  const goldResult = getChartPayload(ohlc, [], 'gold', '4H', null);
  assert.ok(w20Result.markers.some(m => m.text === 'W20 Formation'));
  assert.ok(!w20Result.markers.some(m => m.text === 'GOLD Formation'));
  assert.ok(goldResult.markers.some(m => m.text === 'GOLD Formation'));
  assert.ok(!goldResult.markers.some(m => m.text === 'W20 Formation'));
});

test('D3: harmoniki nie wyciekają między instrumentami', () => {
  const ohlc = {
    symbols: {
      eurusd: {
        symbol: 'eurusd', timeframe: '4H',
        candles: [
          { time: 100, open: 1, high: 2, low: 0.5, close: 1.5 },
          { time: 200, open: 1.5, high: 2.5, low: 1.0, close: 2.0 },
        ],
        markers: [], harmonics: [{
          name: 'Butterfly', symbol: 'eurusd', timeframe: '4H',
          direction: 'bullish', lifecycle: 'forming', status: 'forming',
          points: [{ time: 100, value: 1, label: 'X' }, { time: 200, value: 1.1, label: 'A' }],
        }],
        levels: {}, signal_status: null,
      },
      usdpln: {
        symbol: 'usdpln', timeframe: '4H',
        candles: [
          { time: 100, open: 1, high: 2, low: 0.5, close: 1.5 },
          { time: 200, open: 1.5, high: 2.5, low: 1.0, close: 2.0 },
        ],
        markers: [], harmonics: [{
          name: 'Bat', symbol: 'usdpln', timeframe: '4H',
          direction: 'bearish', lifecycle: 'forming', status: 'forming',
          points: [{ time: 100, value: 4, label: 'X' }, { time: 200, value: 3.9, label: 'A' }],
        }],
        levels: {}, signal_status: null,
      },
    },
  };
  const eurusdResult = getChartPayload(ohlc, [], 'eurusd', '4H', null);
  const usdplnResult = getChartPayload(ohlc, [], 'usdpln', '4H', null);
  assert.equal(eurusdResult.harmonics.length, 1);
  assert.equal(eurusdResult.harmonics[0].name, 'Butterfly');
  assert.equal(usdplnResult.harmonics.length, 1);
  assert.equal(usdplnResult.harmonics[0].name, 'Bat');
  assert.ok(!eurusdResult.harmonics.some(h => h.name === 'Bat'));
  assert.ok(!usdplnResult.harmonics.some(h => h.name === 'Butterfly'));
});

test('D3: klasyczne formacje nie wyciekają między instrumentami', () => {
  const nowSec = Math.floor(Date.parse('2026-11-25T15:00:00Z') / 1000);
  const classicData = {
    schema_version: 2,
    timeframes: {
      '4H': {
        updated: '2026-11-27T03:47:12Z',
        symbols: {
          w20: [{ id: 'w20-1', symbol: 'w20', type: 'double_top', direction: 'bearish', status: 'POTWIERDZONA', created_at: '2026-11-25T15:00:00Z' }],
          us500: [{ id: 'us500-1', symbol: 'us500', type: 'double_bottom', direction: 'bullish', status: 'POTWIERDZONA', created_at: '2026-11-25T15:00:00Z' }],
        },
      },
    },
  };
  const ohlc = {
    symbols: {
      w20: { symbol: 'w20', timeframe: '4H', candles: [{ time: nowSec, open: 1, high: 2, low: 0.5, close: 1.5 }], markers: [], harmonics: [], levels: {}, signal_status: null },
      us500: { symbol: 'us500', timeframe: '4H', candles: [{ time: nowSec, open: 1, high: 2, low: 0.5, close: 1.5 }], markers: [], harmonics: [], levels: {}, signal_status: null },
    },
  };
  const w20Result = getChartPayload(ohlc, [], 'w20', '4H', classicData);
  const us500Result = getChartPayload(ohlc, [], 'us500', '4H', classicData);
  assert.equal(w20Result.classic_patterns.length, 1);
  assert.equal(w20Result.classic_patterns[0].symbol, 'w20');
  assert.equal(us500Result.classic_patterns.length, 1);
  assert.equal(us500Result.classic_patterns[0].symbol, 'us500');
  assert.ok(!w20Result.classic_patterns.some(p => p.symbol === 'us500'));
  assert.ok(!us500Result.classic_patterns.some(p => p.symbol === 'w20'));
});

test('D3: candlePatternMarkersFromPatterns izoluje per symbol', () => {
  const tSec = Math.floor(Date.parse('2026-11-25T10:00:00Z') / 1000);
  const chartTimes = new Set([tSec]);
  const patterns = {
    symbols: {
      w20: {
        '4H': [{
          pattern_id: 'hammer', id: 'hammer_w20_4H_100', pattern: 'hammer', name: 'Hammer',
          symbol: 'w20', timeframe: '4H', direction_mode: 'bullish', direction: 'bullish',
          candle_count: 1, kind: 'single', progress: '1/1', status: 'CONFIRMED',
          recognized: 1, total: 1,
          candles: [{ time: '2026-11-25T10:00:00Z', bar: 1, open: 1, high: 1.1, low: 0.9, close: 1.05, role: 1 }],
          detected_at: '2026-11-25T15:00:00Z', bar_index: 100, missing_element: 'Formacja kompletna.',
          expected_next: { direction: 'bullish' }, description: 'Test hammer',
          confirmation_conditions: [], invalidation_conditions: [],
          invalidation_level: 0.9, next_check_on: '', signal: false, prediction: {},
        }],
      },
      gold: {
        '4H': [{
          pattern_id: 'hammer', id: 'hammer_gold_4H_100', pattern: 'hammer', name: 'Hammer',
          symbol: 'gold', timeframe: '4H', direction_mode: 'bullish', direction: 'bullish',
          candle_count: 1, kind: 'single', progress: '1/1', status: 'CONFIRMED',
          recognized: 1, total: 1,
          candles: [{ time: '2026-11-25T10:00:00Z', bar: 1, open: 1, high: 1.1, low: 0.9, close: 1.05, role: 1 }],
          detected_at: '2026-11-25T15:00:00Z', bar_index: 100, missing_element: 'Formacja kompletna.',
          expected_next: { direction: 'bullish' }, description: 'Test hammer gold',
          confirmation_conditions: [], invalidation_conditions: [],
          invalidation_level: 0.9, next_check_on: '', signal: false, prediction: {},
        }],
      },
    },
  };
  const w20Markers = candlePatternMarkersFromPatterns(patterns, 'w20', '4H', chartTimes);
  const goldMarkers = candlePatternMarkersFromPatterns(patterns, 'gold', '4H', chartTimes);
  assert.equal(w20Markers.length, 1);
  assert.equal(goldMarkers.length, 1);
  assert.ok(w20Markers.every(m => m.type === 'candle_pattern'));
  assert.ok(goldMarkers.every(m => m.type === 'candle_pattern'));
});

test('D3: candlePredictionMarkers izoluje per symbol', () => {
  const chartTimes = new Set([Math.floor(Date.parse('2026-11-25T10:00:00Z') / 1000)]);
  const partials = {
    symbols: {
      eurusd: {
        '4H': [{
          pattern: 'three_white_soldiers', symbol: 'eurusd', timeframe: '4H',
          direction: 'bullish', progress: '3/3', recognized: 3, total: 3,
          status: 'FORMING',
          candles: [{ time: '2026-11-25T10:00:00Z', open: 1, high: 1.1, low: 0.9, close: 1.05, role: 1 }],
          detected_at: '2026-11-25T15:00:00Z', missing_element: 'brak',
          expected_next: { direction: 'bullish' }, prediction: {}, invalidation_level: null,
        }],
      },
      gbpjpy: {
        '4H': [{
          pattern: 'three_black_crows', symbol: 'gbpjpy', timeframe: '4H',
          direction: 'bearish', progress: '3/3', recognized: 3, total: 3,
          status: 'FORMING',
          candles: [{ time: '2026-11-25T10:00:00Z', open: 1.1, high: 1.2, low: 1.0, close: 1.05, role: 1 }],
          detected_at: '2026-11-25T15:00:00Z', missing_element: 'brak',
          expected_next: { direction: 'bearish' }, prediction: {}, invalidation_level: null,
        }],
      },
    },
  };
  const eurusdResult = candlePredictionMarkers(partials, 'eurusd', '4H', chartTimes);
  const gbpjpyResult = candlePredictionMarkers(partials, 'gbpjpy', '4H', chartTimes);
  assert.equal(eurusdResult.markers.length, 1);
  assert.equal(gbpjpyResult.markers.length, 1);
  assert.ok(eurusdResult.markers.every(m => m.type === 'recognized'));
  assert.ok(gbpjpyResult.markers.every(m => m.type === 'recognized'));
});

test('D3: getCandlePatterns izoluje per symbol', () => {
  const data = {
    schema_version: 1,
    symbols: {
      silver: {
        '4H': [{ pattern_id: 'doji', id: 'doji_silver', symbol: 'silver', timeframe: '4H', name: 'Doji', direction: 'neutral', detected_at: '2026-11-25T15:00:00Z' }],
      },
      copper: {
        '4H': [{ pattern_id: 'marubozu', id: 'marubozu_copper', symbol: 'copper', timeframe: '4H', name: 'Marubozu', direction: 'bullish', detected_at: '2026-11-25T15:00:00Z' }],
      },
    },
  };
  const silverPatterns = getCandlePatterns(data, 'silver', '4H');
  const copperPatterns = getCandlePatterns(data, 'copper', '4H');
  assert.equal(silverPatterns.length, 1);
  assert.equal(silverPatterns[0].symbol, 'silver');
  assert.equal(copperPatterns.length, 1);
  assert.equal(copperPatterns[0].symbol, 'copper');
  assert.ok(!silverPatterns.some(p => p.symbol === 'copper'));
  assert.ok(!copperPatterns.some(p => p.symbol === 'silver'));
});

test('D3: wszystkie 11 symboli są rozpoznawane przez formatSymbolName', () => {
  const expected = {
    w20: 'WIG20', us500: 'US500', gold: 'GOLD', silver: 'SILVER',
    eurpln: 'EUR/PLN', eurusd: 'EUR/USD', usdpln: 'USD/PLN', usdjpy: 'USD/JPY',
    copper: 'COPPER', eu50: 'EU50', uk100: 'UK100',
  };
  for (const [symbol, expectedName] of Object.entries(expected)) {
    assert.equal(formatSymbolName(symbol), expectedName);
  }
});

test('D3: getChartPayload filtruje obce symbole w markerach', () => {
  const ohlc = {
    symbols: {
      w20: {
        symbol: 'w20', timeframe: '4H',
        candles: [
          { time: 100, open: 1, high: 2, low: 0.5, close: 1.5 },
          { time: 200, open: 1.5, high: 2.5, low: 1.0, close: 2.0 },
        ],
        markers: [
          { time: 100, symbol: 'w20', timeframe: '4H', shape: 'square', text: 'W20 Marker' },
          { time: 100, symbol: 'gold', timeframe: '4H', shape: 'square', text: 'GOLD Marker' },
        ],
        harmonics: [],
        levels: {}, signal_status: null,
      },
    },
  };
  const result = getChartPayload(ohlc, [], 'w20', '4H', null);
  assert.ok(result);
  assert.ok(result.markers.some(m => m.text === 'W20 Marker'));
  assert.ok(!result.markers.some(m => m.text === 'GOLD Marker'));
});

test('D3: brak danych instrumentu — getChartPayload zwraca null', () => {
  const ohlc = { symbols: {} };
  assert.equal(getChartPayload(ohlc, [], 'w20', '4H', null), null);
  assert.equal(getChartPayload(ohlc, [], 'gold', '4H', null), null);
  assert.equal(getChartPayload(ohlc, [], 'uk100', '1H', null), null);
});

test('D3: poziomy Entry/SL/TP/RR izolowane per symbol', () => {
  const ohlc = {
    symbols: {
      w20: {
        symbol: 'w20', timeframe: '4H',
        candles: [{ time: 100, open: 4000, high: 4100, low: 3950, close: 4050 }],
        markers: [], harmonics: [], levels: { entry: 4050, stop: 3950, target: 4250 }, levels_timeframe: '4H',
        signal_status: null,
      },
      gold: {
        symbol: 'gold', timeframe: '4H',
        candles: [{ time: 100, open: 3500, high: 3550, low: 3450, close: 3520 }],
        markers: [], harmonics: [], levels: { entry: 3520, stop: 3450, target: 3700 }, levels_timeframe: '4H',
        signal_status: null,
      },
    },
  };
  const w20Result = getChartPayload(ohlc, [], 'w20', '4H', null);
  const goldResult = getChartPayload(ohlc, [], 'gold', '4H', null);
  assert.equal(w20Result.levels.entry, 4050);
  assert.equal(w20Result.levels.stop, 3950);
  assert.equal(w20Result.levels.target, 4250);
  assert.equal(goldResult.levels.entry, 3520);
  assert.equal(goldResult.levels.stop, 3450);
  assert.equal(goldResult.levels.target, 3700);
  assert.notEqual(w20Result.levels.entry, goldResult.levels.entry);
});
});
