import { useRef, useState, useEffect, useCallback, useMemo } from 'react';
import { formatPrice } from '../../utils/format.js';

const UP_COLOR = '#45e18c';
const DOWN_COLOR = '#ff5147';
const EMA20_COLOR = '#388eff';
const EMA50_COLOR = '#ffd474';
const DC_COLOR = '#b8b2b2';
const ENTRY_COLOR = '#bb86fc';
const SL_COLOR = '#ff5147';
const TP_COLOR = '#45e18c';
const CLOSE_COLOR = '#ffffff';
const SMA50_COLOR = '#8b5cf6';
const SMA200_COLOR = '#f43f5e';
const PIVOT_COLOR = '#a855f7';

const NAMES = {
  US500: 'US500',
  UK100: 'UK100',
  EURUSD: 'EUR/USD',
  USDJPY: 'USD/JPY',
  GOLD: 'GOLD',
};

const MIN_VISIBLE_CANDLES = 20;
const DEFAULT_VISIBLE_CANDLES = 120;
const PAD = { left: 55, right: 165, top: 25, bottom: 40 };
const LABEL_COLUMN_X = 12; // odległość etykiety od prawej krawędzi obszaru wykresu
const DATE_LABEL_MIN_SPACING_PX = 80;
const LEVEL_LABEL_MIN_GAP_PX = 14;

const LEVEL_LABELS_PL = {
  entry: 'Wejście',
  stop: 'Stop Loss',
  target: 'Take Profit',
  close: 'Ostatnie zamknięcie',
  pp: 'PP',
  r1: 'R1',
  r2: 'R2',
  r3: 'R3',
  s1: 'S1',
  s2: 'S2',
  s3: 'S3',
};

function fmtPrice(symbol, v) {
  if (v == null) return '—';
  return formatPrice(symbol, v);
}

function levelText(kind, symbol, v) {
  return `${LEVEL_LABELS_PL[kind] || kind} ${fmtPrice(symbol, v)}`;
}

function formatSymbolNameFromSignal(signal) {
  if (!signal) return '—';
  const xtb = signal.xtb_symbol || signal.symbol || '—';
  return NAMES[xtb] || xtb;
}

function safeRect(el) {
  if (!el) return { left: 0, top: 0, width: 0, height: 0 };
  try {
    const r = el.getBoundingClientRect();
    return { left: r.left || 0, top: r.top || 0, width: r.width || 0, height: r.height || 0 };
  } catch {
    return { left: 0, top: 0, width: 0, height: 0 };
  }
}

export default function PriceChart({ chart, signal, loading, error, symbol }) {
  const containerRef = useRef(null);
  const svgRef = useRef(null);
  const [dims, setDims] = useState({ w: 700, h: 360 });
  const [view, setView] = useState(null);
  const [pointerStart, setPointerStart] = useState(null);
  const [overlayLevels, setOverlayLevels] = useState(null);
  const [toggles, setToggles] = useState({ sma50: true, sma200: true, crosses: true, pivot: true });

  const toggle = (k) => setToggles((prev) => ({ ...prev, [k]: !prev[k] }));

  const candlesAll = (chart && chart.candles) || [];
  const n = candlesAll.length;
  const decimals = chart ? chart.decimals : 2;
  const lastClose = chart ? chart.last_close : null;

  const defaultStart = Math.max(0, n - DEFAULT_VISIBLE_CANDLES);
  const defaultEnd = Math.max(0, n - 1);
  const dimsRef = useRef(dims);
  dimsRef.current = dims;

  const measure = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const { width: w, height: h } = safeRect(el);
    const nextW = w > 0 ? w : dimsRef.current.w;
    const nextH = h > 0 ? h : dimsRef.current.h;
    setDims((prev) => (prev.w === nextW && prev.h === nextH ? prev : { w: nextW, h: nextH }));
  }, []);

  useEffect(() => {
    measure();
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  }, [measure]);

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    el.style.touchAction = 'none';
    const onWheel = (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (n === 0) return;
      const rect = safeRect(el);
      const plotW = rect.width - PAD.left - PAD.right;
      if (plotW <= 0) return;
      const centerX = e.clientX - rect.left;
      const rel = Math.min(1, Math.max(0, centerX / plotW));
      const factor = e.deltaY > 0 ? 1.15 : 0.87;
      const cur = view ?? { start: defaultStart, end: defaultEnd };
      let len = cur.end - cur.start + 1;
      let newLen = Math.round(len * factor);
      newLen = Math.min(Math.max(newLen, MIN_VISIBLE_CANDLES), n);
      const newStart = Math.round(cur.start + (len - newLen) * rel);
      const clampedStart = Math.min(Math.max(newStart, 0), n - newLen);
      setView({ start: clampedStart, end: clampedStart + newLen - 1 });
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel, { passive: false });
  }, [n, view, defaultStart]);

  const onPointerDown = useCallback((e) => {
    if (e.button !== 0 && e.pointerType !== 'touch') return;
    if (n === 0) return;
    const cur = view ?? { start: defaultStart, end: defaultEnd };
    setPointerStart({ clientX: e.clientX, viewStart: cur.start, viewEnd: cur.end });
    const el = svgRef.current;
    if (el) el.setPointerCapture(e.pointerId);
  }, [n, view, defaultStart]);

  const onPointerMove = useCallback((e) => {
    if (!pointerStart) return;
    e.preventDefault();
    const el = svgRef.current;
    if (!el) return;
    const rect = safeRect(el);
    const plotW = rect.width - PAD.left - PAD.right;
    if (plotW <= 0) return;
    const cur = view ?? { start: defaultStart, end: defaultEnd };
    const len = cur.end - cur.start + 1;
    const pxPerIndex = plotW / Math.max(len, 1);
    const deltaIdx = Math.round((e.clientX - pointerStart.clientX) / pxPerIndex);
    let start = pointerStart.viewStart - deltaIdx;
    let end = pointerStart.viewEnd - deltaIdx;
    start = Math.min(Math.max(start, 0), n - len);
    end = start + len - 1;
    setView({ start, end });
  }, [pointerStart, n, view, defaultStart]);

  const onPointerUp = useCallback(() => {
    setPointerStart(null);
    const el = svgRef.current;
    if (el) el.releasePointerCapture();
  }, []);

  const onDoubleClick = useCallback(() => setView(null), []);

  const finalView = useMemo(() => {
    if (n === 0) return { start: 0, end: -1 };
    if (view) {
      let { start, end } = view;
      let len = end - start + 1;
      len = Math.min(Math.max(len, MIN_VISIBLE_CANDLES), n);
      start = Math.min(Math.max(start, 0), n - len);
      end = start + len - 1;
      return { start, end };
    }
    return { start: defaultStart, end: defaultEnd };
  }, [n, view, defaultStart, defaultEnd]);

  const visible = candlesAll.slice(finalView.start, finalView.end + 1);
  const { w, h } = dims;
  const plotW = w - PAD.left - PAD.right;
  const plotH = h - PAD.top - PAD.bottom;
  const visibleLen = visible.length;

  // Zakres osi Y wyłącznie z widocznych świec (poziomy nie rozszerzają zakresu).
  let minY = Infinity;
  let maxY = -Infinity;
  visible.forEach((c) => {
    if (c.l != null && c.l < minY) minY = c.l;
    if (c.h != null && c.h > maxY) maxY = c.h;
    if (c.c != null) {
      if (c.c < minY) minY = c.c;
      if (c.c > maxY) maxY = c.c;
    }
  });
  if (!isFinite(minY)) { minY = 0; maxY = 1; }

  const range = maxY - minY;
  const padPct = range > 0 ? 0.08 : 0;
  const yMin = minY - range * padPct;
  const yMax = maxY + range * padPct;
  const yScale = plotH / (yMax - yMin);
  const yFor = (val) => PAD.top + (yMax - val) * yScale;

  // Poziome linie Wejścia/SL/TP z sygnału — rysowane tylko gdy cena mieści się
  // w widocznym zakresie osi cen (yMin <= v <= yMax), bez przyklejania do krawędzi.
  const levelLines = [];
  if (signal && signal.entry != null) {
    levelLines.push({ v: signal.entry, kind: 'entry', color: ENTRY_COLOR, x1: PAD.left, x2: PAD.left + plotW });
    if (signal.stop != null) levelLines.push({ v: signal.stop, kind: 'stop', color: SL_COLOR, x1: PAD.left, x2: PAD.left + plotW });
    if (signal.target != null) levelLines.push({ v: signal.target, kind: 'target', color: TP_COLOR, x1: PAD.left, x2: PAD.left + plotW });
  }
  const inRange = (v) => v != null && isFinite(v) && v >= yMin && v <= yMax;
  const levelLinesInRange = levelLines.filter((lv) => inRange(lv.v));

  const candleWidth = Math.max(1, Math.min(6, (plotW / Math.max(visibleLen, 1)) * 0.6));

  const xFor = (i) => PAD.left + (i / Math.max(visibleLen - 1, 0)) * plotW;

  // Oś dat: minimalny odstęp 80 px; ostatnia etykieta nie nachodzi na poprzednią.
  const pxPerCandle = plotW / Math.max(visibleLen - 1, 1);
  let xStep = Math.max(1, Math.ceil(DATE_LABEL_MIN_SPACING_PX / Math.max(pxPerCandle, 1e-6)));
  const xDateIndices = [];
  for (let i = 0; i < visibleLen; i += xStep) xDateIndices.push(i);
  const lastIdx = visibleLen - 1;
  if (xDateIndices[xDateIndices.length - 1] !== lastIdx) {
    const prev = xDateIndices[xDateIndices.length - 1];
    if ((lastIdx - prev) * pxPerCandle >= DATE_LABEL_MIN_SPACING_PX) xDateIndices.push(lastIdx);
  }
  const xDates = xDateIndices.map((i) => ({ time: visible[i].time, i }));

  const yTicks = 5;
  const yStep = (yMax - yMin) / yTicks;

  const svgCandles = visible.map((c, i) => {
    const x = xFor(i);
    const openY = yFor(c.o);
    const closeY = yFor(c.c);
    const highY = yFor(c.h);
    const lowY = yFor(c.l);
    const isUp = c.c >= c.o;
    return (
      <g key={`c-${i}`}>
        <line x1={x} y1={highY} x2={x} y2={lowY} stroke={isUp ? UP_COLOR : DOWN_COLOR} strokeWidth={1} />
        <rect
          x={x - candleWidth / 2}
          y={Math.min(openY, closeY)}
          width={candleWidth}
          height={Math.max(1, Math.abs(closeY - openY))}
          fill={isUp ? UP_COLOR : DOWN_COLOR}
        />
      </g>
    );
  });

  const makePath = (key, vals) => {
    const pts = visible.filter((c) => c[key] != null).map((c, i) => {
      const x = xFor(i);
      const ey = yFor(c[key]);
      return i === 0 ? `M ${x} ${ey}` : `L ${x} ${ey}`;
    });
    return pts.join(' ');
  };
  const svgEma20 = makePath('ema20', 'ema20');
  const svgSma50 = makePath('sma50', 'sma50');
  const svgSma200 = makePath('sma200', 'sma200');
  const svgDcUp = makePath('donchian_upper', 'donchian_upper');
  const svgDcLow = makePath('donchian_lower', 'donchian_lower');

  // Znaczniki krzyży średnich (złoty krzyż ▲, krzyż śmierci ▼) — indeksy względem
  // okna ostatnich 500 świec (chart.crosses); przeliczone na indeks w widoku.
  const svgCrosses = toggles.crosses ? ((chart && chart.crosses) || []).filter((cr) => {
    const ci = cr.index - finalView.start;
    return ci >= 0 && ci < visibleLen;
  }).map((cr, ci) => {
    const i = cr.index - finalView.start;
    const x = xFor(i);
    const candle = visible[i];
    const y = yFor(candle.sma50 != null ? candle.sma50 : candle.c);
    const up = cr.typ === 'złoty krzyż';
    return (
      <text key={`cross-${ci}`} x={x} y={y - 7} textAnchor="middle" fill={up ? '#45e18c' : '#ff5147'} fontSize={12} fontWeight={900}>
        {up ? '▲' : '▼'}
      </text>
    );
  }) : [];

  const svgYLabels = [];
  const svgYGrid = [];
  for (let t = 0; t <= yTicks; t++) {
    const val = yMin + t * yStep;
    const yy = yFor(val);
    svgYLabels.push(<text key={`y-${t}`} x={PAD.left - 8} y={yy + 4} textAnchor="end" fill="#b8b2b2" fontSize={10} fontFamily="system-ui">{fmtPrice(symbol, val)}</text>);
    svgYGrid.push(<line key={`yg-${t}`} x1={PAD.left} y1={yy} x2={PAD.left + plotW} y2={yy} stroke="#211818" strokeWidth={1} />);
  }

  const svgXLabels = xDates.map(({ time, i }, ti) => {
    const xx = xFor(i);
    return <text key={`x-${ti}`} x={xx} y={PAD.top + plotH + 20} textAnchor="middle" fill="#b8b2b2" fontSize={10} fontFamily="system-ui">{time}</text>;
  });

  // Pivoty tygodniowe (chart.pivots_weekly): dla każdego tygodnia osobny odcinek
  // poziomy od pierwszej do ostatniej świecy tego tygodnia; etykiety tylko przy
  // bieżącym tygodniu; przy >150 widocznych świec tylko bieżący tydzień.
  const pivotsWeekly = (chart && chart.pivots_weekly) || [];
  const lastBarDate = chart ? chart.last_bar_date : null;
  const currentWeek = lastBarDate ? pivotsWeekly.find((p) => p.od <= lastBarDate && lastBarDate <= p.do) : null;
  const maxWeekLabel = 'S3';
  const pivotLevelsOrder = ['PP', 'R1', 'R2', 'R3', 'S1', 'S2', 'S3'];
  const pivotSegmentLevelColors = { PP: PIVOT_COLOR, R1: PIVOT_COLOR, R2: PIVOT_COLOR, R3: PIVOT_COLOR, S1: PIVOT_COLOR, S2: PIVOT_COLOR, S3: PIVOT_COLOR };

  // Znajdź indeksy widocznych świec należące do danego tygodnia (od..do).
  const visibleByWeek = pivotsWeekly.map((p) => {
    const idxs = [];
    visible.forEach((c, i) => {
      const t = c.time;
      if (t >= p.od && t <= p.do) idxs.push(i);
    });
    return { ...p, idxs };
  });

  const drawAllWeeks = visibleLen <= 150 && toggles.pivot;
  const drawCurrentWeekOnly = visibleLen > 150 && toggles.pivot;

  const svgPivotSegments = [];
  const labelEntries = []; // { y, text, color, xLevel, kind } — etykiety w kolumnie po prawej

  // Poziomy Wejścia/SL/TP (pełna szerokość) + linia ostatniego zamknięcia.
  levelLinesInRange.forEach((lv) => {
    svgPivotSegments.push(<line key={`lv-${lv.kind}`} x1={lv.x1} y1={yFor(lv.v)} x2={lv.x2} y2={yFor(lv.v)} stroke={lv.color} strokeWidth={1.5} strokeDasharray="6,4" />);
    labelEntries.push({ y: yFor(lv.v), text: levelText(lv.kind, symbol, lv.v), color: lv.color, xLevel: lv.x2, kind: lv.kind });
  });

  if (lastClose != null && isFinite(lastClose) && inRange(lastClose)) {
    svgPivotSegments.push(<line key="lv-close" x1={PAD.left} y1={yFor(lastClose)} x2={PAD.left + plotW} y2={yFor(lastClose)} stroke={CLOSE_COLOR} strokeWidth={1} strokeDasharray="2,3" opacity={0.6} data-value={String(lastClose)} />);
    labelEntries.push({ y: yFor(lastClose), text: levelText('close', symbol, lastClose), color: CLOSE_COLOR, xLevel: PAD.left + plotW, kind: 'close' });
  }

  // Odcinki pivotów tygodniowych.
  const weeksToDraw = drawAllWeeks ? visibleByWeek : drawCurrentWeekOnly && currentWeek ? [visibleByWeek.find((w) => w.od === currentWeek.od && w.do === currentWeek.do)] : [];
  weeksToDraw.forEach((w) => {
    if (!w || w.idxs.length === 0) return;
    const x1 = xFor(w.idxs[0]);
    const x2 = xFor(w.idxs[w.idxs.length - 1]);
    const isCurrent = currentWeek && w.od === currentWeek.od && w.do === currentWeek.do;
    pivotLevelsOrder.forEach((key) => {
      const v = w[key];
      if (!inRange(v)) return;
      svgPivotSegments.push(<line key={`pw-${w.od}-${key}`} x1={x1} y1={yFor(v)} x2={x2} y2={yFor(v)} stroke={pivotSegmentLevelColors[key]} strokeWidth={1} opacity={isCurrent ? 0.9 : 0.5} />);
      // Etykiety poziomów tylko przy bieżącym tygodniu, w kolumnie po prawej.
      if (isCurrent && toggles.pivot) {
        labelEntries.push({ y: yFor(v), text: `${key} ${fmtPrice(symbol, v)}`, color: PIVOT_COLOR, xLevel: x2, kind: `pivot-${key}` });
      }
    });
  });

  // Algorytm rozsuwania etykiet: sortuj po y, wymuś min. odstęp LEVEL_LABEL_MIN_GAP_PX,
  // przesuwaj w obrębie obszaru wykresu, rysuj łącznik gdy etykieta została przesunięta.
  labelEntries.sort((a, b) => a.y - b.y);
  const placedLabels = [];
  for (const e of labelEntries) {
    let yy = e.y;
    for (const p of placedLabels) {
      if (Math.abs(yy - p.y) < LEVEL_LABEL_MIN_GAP_PX) yy = p.y + LEVEL_LABEL_MIN_GAP_PX;
    }
    yy = Math.min(Math.max(yy, PAD.top + 6), PAD.top + plotH - 6);
    const shifted = Math.abs(yy - e.y) > 1;
    placedLabels.push({ ...e, y: yy, shifted });
  }

  const svgPivotLabels = placedLabels.map((e, i) => {
    const labelX = PAD.left + plotW + LABEL_COLUMN_X;
    const connector = e.shifted ? (
      <line key={`lc-${i}`} x1={e.xLevel} y1={e.y} x2={labelX - 4} y2={e.y} stroke="#b8b2b2" strokeWidth={1} strokeOpacity={0.5} />
    ) : null;
    return (
      <g key={`pl-${i}`}>
        {connector}
        <text x={labelX} y={e.y + 4} fill={e.color} fontSize={11} fontWeight={800} fontFamily="system-ui" textAnchor="start">{e.text}</text>
      </g>
    );
  });

  const svgCloseLine = null;
  const svgCloseLabel = null;

  const containerStyle = {
    width: '100%',
    height: h + 'px',
    overflow: 'auto',
    userSelect: 'none',
    WebkitUserSelect: 'none',
    touchAction: 'none',
  };
  const svgStyle = {
    display: 'block',
    background: '#0e0d0d',
    userSelect: 'none',
    WebkitUserSelect: 'none',
    touchAction: 'none',
  };

  const onDragStart = (e) => e.preventDefault();
  const onSelectStart = (e) => e.preventDefault();

  const title = signal ? `Wykres — ${formatSymbolNameFromSignal(signal)} (D1)` : 'Wykres D1';
  const visibleCount = finalView.end - finalView.start + 1;
  const isDefaultView = view === null;

  if (!chart || !chart.candles || chart.candles.length === 0) {
    return (
      <div className="chart-panel chart-empty" style={containerStyle}>
        <p>Brak danych wykresu.</p>
        <p className="chart-error-detail">Brak świec D1 do wyświetlenia.</p>
      </div>
    );
  }

  return (
    <div className="price-chart-svg" style={{ width: '100%', height: h + 'px', position: 'relative', userSelect: 'none', WebkitUserSelect: 'none', touchAction: 'none' }} onDragStart={onDragStart} onSelectStart={onSelectStart}>
      <div className="chart-actions" style={{ marginBottom: 8, display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
        <button type="button" onClick={() => setView(null)} disabled={isDefaultView} className="chart-reset-btn" aria-label="Resetuj widok do ostatnich 120 świec">
          Resetuj widok
        </button>
        <div className="chart-toggles" style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" checked={toggles.sma50} onChange={() => toggle('sma50')} /> SMA 50
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" checked={toggles.sma200} onChange={() => toggle('sma200')} /> SMA 200
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" checked={toggles.crosses} onChange={() => toggle('crosses')} /> Krzyże
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" checked={toggles.pivot} onChange={() => toggle('pivot')} /> Pivot (tydzień)
          </label>
        </div>
      </div>
      <div ref={containerRef} className="svg-container" style={containerStyle} onDragStart={onDragStart} onSelectStart={onSelectStart}>
        <svg
          ref={svgRef}
          width="100%"
          height="100%"
          viewBox={`0 0 ${w} ${h}`}
          preserveAspectRatio="xMidYMid meet"
          style={svgStyle}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerLeave={onPointerUp}
          onDoubleClick={onDoubleClick}
          onDragStart={onDragStart}
          onSelectStart={onSelectStart}
        >
          <defs>
            <style>{`
              .axis-text { fill: #b8b2b2; font-size: 10px; font-family: system-ui, sans-serif; }
              .level-text { font-size: 11px; font-weight: 800; font-family: system-ui, sans-serif; }
              .close-text { fill: #ffffff; font-size: 10px; font-family: system-ui, sans-serif; }
            `}</style>
          </defs>
          {svgYGrid.length > 0 ? <g>{svgYGrid}</g> : null}
          {svgEma20 ? <path d={svgEma20} fill="none" stroke={EMA20_COLOR} strokeWidth={1.5} /> : null}
          {toggles.sma50 && svgSma50 ? <path d={svgSma50} fill="none" stroke={SMA50_COLOR} strokeWidth={1.5} /> : null}
          {toggles.sma200 && svgSma200 ? <path d={svgSma200} fill="none" stroke={SMA200_COLOR} strokeWidth={1.5} /> : null}
          {toggles.crosses && svgDcUp ? <path d={svgDcUp} fill="none" stroke={DC_COLOR} strokeWidth={1} strokeDasharray="4,4" opacity={0.7} /> : null}
          {toggles.crosses && svgDcLow ? <path d={svgDcLow} fill="none" stroke={DC_COLOR} strokeWidth={1} strokeDasharray="4,4" opacity={0.7} /> : null}
          <g>{svgCandles}</g>
          <g>{svgPivotSegments}</g>
          <g>{svgCrosses}</g>
          <g>{svgYLabels}</g>
          <g>{svgXLabels}</g>
          <g>{svgPivotLabels}</g>
        </svg>
      </div>
    </div>
  );
}