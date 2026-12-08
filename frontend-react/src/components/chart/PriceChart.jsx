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
const PAD = { left: 55, right: 130, top: 25, bottom: 40 };
const HINT_TEXT = 'Kółko myszy: powiększ/pomniejsz. Przeciągnij: przesuń. Dwuklik: reset.';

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

function symbolKey(signal) {
  if (!signal) return 'eurusd';
  return String(signal.xtb_symbol || signal.symbol || 'eurusd').toLowerCase();
}

function fmtPrice(symbol, v) {
  if (v == null) return '—';
  return formatPrice(symbol, v);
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

  // Poziome linie: Wejście/SL/TP z sygnału oraz pivoty z chart.pivots.
  const levels = [];
  if (signal && signal.entry != null) {
    levels.push({ v: signal.entry, label: LEVEL_LABELS_PL.entry, color: ENTRY_COLOR, kind: 'entry' });
    if (signal.stop != null) levels.push({ v: signal.stop, label: LEVEL_LABELS_PL.stop, color: SL_COLOR, kind: 'stop' });
    if (signal.target != null) levels.push({ v: signal.target, label: LEVEL_LABELS_PL.target, color: TP_COLOR, kind: 'target' });
  }
  const pivots = chart ? chart.pivots : null;
  if (pivots) {
    const pivotEntries = [
      { key: 'pp', label: LEVEL_LABELS_PL.pp },
      { key: 'r1', label: LEVEL_LABELS_PL.r1 },
      { key: 'r2', label: LEVEL_LABELS_PL.r2 },
      { key: 'r3', label: LEVEL_LABELS_PL.r3 },
      { key: 's1', label: LEVEL_LABELS_PL.s1 },
      { key: 's2', label: LEVEL_LABELS_PL.s2 },
      { key: 's3', label: LEVEL_LABELS_PL.s3 },
    ];
    pivotEntries.forEach(({ key, label }) => {
      const v = pivots[key];
      if (v != null) levels.push({ v, label, color: PIVOT_COLOR, kind: 'pivot' });
    });
  }

  const levelPlaced = levels.map((lv) => {
    let inRange = true;
    let edge = null;
    if (lv.v < minY) { inRange = false; edge = 'bottom'; }
    else if (lv.v > maxY) { inRange = false; edge = 'top'; }
    return { ...lv, inRange, edge };
  });

  const candleWidth = Math.max(1, Math.min(6, (plotW / Math.max(visibleLen, 1)) * 0.6));

  const xFor = (i) => PAD.left + (i / Math.max(visibleLen - 1, 0)) * plotW;

  const xStep = Math.max(1, Math.floor(visibleLen / 6));
  const xDates = visible.filter((_, i) => i % xStep === 0 || i === visibleLen - 1);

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

  const svgYLabels = [];
  const svgYGrid = [];
  for (let t = 0; t <= yTicks; t++) {
    const val = yMin + t * yStep;
    const yy = yFor(val);
    svgYLabels.push(<text key={`y-${t}`} x={PAD.left - 8} y={yy + 4} textAnchor="end" fill="#b8b2b2" fontSize={10} fontFamily="system-ui">{fmtPrice(symbol, val)}</text>);
    svgYGrid.push(<line key={`yg-${t}`} x1={PAD.left} y1={yy} x2={PAD.left + plotW} y2={yy} stroke="#211818" strokeWidth={1} />);
  }

  const svgXLabels = xDates.map(({ time }, ti) => {
    const i = visible.findIndex((c) => c.time === time);
    const xx = xFor(i);
    return <text key={`x-${ti}`} x={xx} y={PAD.top + plotH + 20} textAnchor="middle" fill="#b8b2b2" fontSize={10} fontFamily="system-ui">{time}</text>;
  });

  const svgLevels = [];
  const svgLevelLabels = [];
  levelPlaced.forEach((lv) => {
    let yy = yFor(lv.v);
    let x = PAD.left + plotW + 8;
    let textAnchor = 'start';
    if (!lv.inRange) {
      yy = lv.edge === 'top' ? PAD.top : PAD.top + plotH;
      x = PAD.left + plotW + 8;
    }
    svgLevels.push(<line key={`lv-${lv.label}-${lv.kind}`} x1={PAD.left} y1={yy} x2={PAD.left + plotW} y2={yy} stroke={lv.color} strokeWidth={1.5} strokeDasharray="6,4" />);
    svgLevelLabels.push(<text key={`lbl-${lv.label}-${lv.kind}`} x={x} y={yy + 4} fill={lv.color} fontSize={11} fontWeight={800} fontFamily="system-ui" textAnchor={textAnchor}>{lv.label} {fmtPrice(symbol, lv.v)}</text>);
  });

  // Stała linia "Ostatnie zamknięcie" z ostatniej świecy całego zbioru (niezależnie od widoku).
  let svgCloseLine = null;
  let svgCloseLabel = null;
  if (lastClose != null && isFinite(lastClose)) {
    const lastCloseY = yFor(lastClose);
    svgCloseLine = <line x1={PAD.left} y1={lastCloseY} x2={PAD.left + plotW} y2={lastCloseY} stroke={CLOSE_COLOR} strokeWidth={1} strokeDasharray="2,3" opacity={0.6} data-value={String(lastClose)} />;
    svgCloseLabel = <text x={PAD.left + plotW + 8} y={lastCloseY + 4} fill={CLOSE_COLOR} fontSize={10} fontFamily="system-ui">Ostatnie zamknięcie: {fmtPrice(symbol, lastClose)}</text>;
  }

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
          {svgSma50 ? <path d={svgSma50} fill="none" stroke={SMA50_COLOR} strokeWidth={1.5} /> : null}
          {svgSma200 ? <path d={svgSma200} fill="none" stroke={SMA200_COLOR} strokeWidth={1.5} /> : null}
          {svgDcUp ? <path d={svgDcUp} fill="none" stroke={DC_COLOR} strokeWidth={1} strokeDasharray="4,4" opacity={0.7} /> : null}
          {svgDcLow ? <path d={svgDcLow} fill="none" stroke={DC_COLOR} strokeWidth={1} strokeDasharray="4,4" opacity={0.7} /> : null}
          <g>{svgCandles}</g>
          <g>{svgLevels}</g>
          {svgCloseLine}
          <g>{svgYLabels}</g>
          <g>{svgXLabels}</g>
          <g>{svgLevelLabels}</g>
          {svgCloseLabel}
        </svg>
      </div>
      <div className="chart-actions" style={{ marginTop: 8, display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
        <button type="button" onClick={() => setView(null)} disabled={isDefaultView} className="chart-reset-btn" aria-label="Resetuj widok do ostatnich 120 świec">
          Resetuj widok
        </button>
        <div className="chart-toggles" style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" defaultChecked /> SMA 50
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" defaultChecked /> SMA 200
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" defaultChecked /> Krzyże
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, cursor: 'pointer' }}>
            <input type="checkbox" defaultChecked /> Pivot (tydzień)
          </label>
        </div>
        <span className="chart-info">{title} · widok {visibleCount} z {n} świec · Ceny z Yahoo są orientacyjne względem CFD XTB</span>
        <span className="chart-hint">{HINT_TEXT}</span>
      </div>
    </div>
  );
}