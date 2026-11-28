import test from 'node:test';
import assert from 'node:assert/strict';
import {
  chartMarkers,
  candlePredictionMarkers,
  currentDecision,
  formatPrice,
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

test('candlePredictionMarkers: brak wpływu na entry_readiness, levels, signal_status', () => {
  const source = {
    symbols: {
      eurusd: {
        '4H': [partial('eurusd', '4H', 'FORMING', 'bullish', bullishCandles, '2026-11-25T15:00:00Z', {
          confirmation_threshold: 1.2,
          invalidation_level: 0.9,
        })],
      },
    },
  };
  const before = JSON.stringify(source);
  candlePredictionMarkers(source, 'eurusd', '4H', chartTimes);
  const after = JSON.stringify(source);
  assert.equal(before, after, 'dane wejściowe nie mogą zostać zmodyfikowane');
});
