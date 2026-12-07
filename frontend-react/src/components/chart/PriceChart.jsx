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
const HINT_TEXT = 'Kóko myszy: powiksz/pomniejsz. Przecignij: przesu. Dwuklik: reset.';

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

  const candlesAll = (chart && chart.candles) || [];
  const n = candlesAll.length;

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
  const xFor = (i) => PAD.left + (i / Math.max(visibleLen - 1, 0)) * plotW;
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

  const hasSignal = signal && signal.entry != null;
  const levels = [];
  if (hasSignal) {
    levels.push({ v: signal.entry, label: 'Wejście', color: ENTRY_COLOR });
    if (signal.stop != null) levels.push({ v: signal.stop, label: 'SL', color: SL_COLOR });
    if (signal.target != null) levels.push({ v: signal.target, label: 'TP', color: TP_COLOR });
  }

  const levelPlaced = levels.map((lv) => {
    let inRange = true;
    let edge = null;
    if (lv.v < minY) { inRange = false; edge = 'bottom'; }
    else if (lv.v > maxY) { inRange = false; edge = 'top'; }
    return { ...lv, inRange, edge };
  });

  let rangeMin = minY;
  let rangeMax = maxY;
  const inRangeLevels = levelPlaced.filter((lv) => lv.inRange);
  if (inRangeLevels.length > 0) {
    const lvMin = Math.min(...inRangeLevels.map((lv) => lv.v));
    const lvMax = Math.max(...inRangeLevels.map((lv) => lv.v));
    if (lvMin < rangeMin) rangeMin = lvMin;
    if (lvMax > rangeMax) rangeMax = lvMax;
  }

  const range = rangeMax - rangeMin;
  const padPct = range > 0 ? 0.08 : 0;
  const yMin = rangeMin - range * padPct;
  const yMax = rangeMax + range * padPct;
  const yScale = plotH / (yMax - yMin);

  const yFor = (val) => PAD.top + (yMax - val) * yScale;

  const candleWidth = Math.max(1, Math.min(6, (plotW / Math.max(visibleLen, 1)) * 0.6));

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
  const svgEma50 = makePath('ema50', 'ema50');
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
    svgLevels.push(<line key={`lv-${lv.label}`} x1={PAD.left} y1={yy} x2={PAD.left + plotW} y2={yy} stroke={lv.color} strokeWidth={1.5} strokeDasharray="6,4" />);
    svgLevelLabels.push(<text key={`lbl-${lv.label}`} x={x} y={yy + 4} fill={lv.color} fontSize={11} fontWeight={800} fontFamily="system-ui" textAnchor={textAnchor}>{lv.label} {fmtPrice(symbol, lv.v)}</text>);
  });

  let svgCloseLine = null;
  let svgCloseLabel = null;
  if (visibleLen > 0) {
    const lastCloseY = yFor(visible[visibleLen - 1].c);
    svgCloseLine = <line x1={PAD.left} y1={lastCloseY} x2={PAD.left + plotW} y2={lastCloseY} stroke={CLOSE_COLOR} strokeWidth={1} strokeDasharray="2,3" opacity={0.6} />;
    svgCloseLabel = <text x={PAD.left + plotW + 8} y={lastCloseY + 4} fill={CLOSE_COLOR} fontSize={10} fontFamily="system-ui">Ostatnie zamknicie: {fmtPrice(symbol, visible[visibleLen - 1].c)}</text>;
  }

  const title = signal ? `Wykres — ${formatSymbolNameFromSignal(signal)} (D1)` : 'Wykres D1';
  const visibleCount = finalView.end - finalView.start + 1;
  const isDefaultView = view === null;

  if (!chart || !chart.candles || chart.candles.length === 0) {
    return (
      <div className="chart-panel chart-empty">
        <p>Brak danych wykresu.</p>
        <p className="chart-error-detail">Brak świec D1 do wyświetlenia.</p>
      </div>
    );
  }

  return (
    <div className="price-chart-svg" style={{ width: '100%', height: h + 'px', position: 'relative' }}>
      <div ref={containerRef} className="svg-container" style={{ width: '100%', height: h + 'px', overflow: 'auto' }}>
        <svg
          ref={svgRef}
          width="100%"
          height="100%"
          viewBox={`0 0 ${w} ${h}`}
          preserveAspectRatio="xMidYMid meet"
          style={{ display: 'block', background: '#0e0d0d' }}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerLeave={onPointerUp}
          onDoubleClick={onDoubleClick}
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
          {svgEma50 ? <path d={svgEma50} fill="none" stroke={EMA50_COLOR} strokeWidth={1.5} /> : null}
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
        <button type="button" onClick={() => setView(null)} disabled={isDefaultView} className="chart-reset-btn" aria-label="Resetuj widok do ostatnich 120 wiec">
          Resetuj widok
        </button>
        <span className="chart-info">{title} · widok {visibleCount} z {n} wiec · Ceny z Yahoo s orientacyjne wzgldem CFD XTB</span>
        <span className="chart-hint">{HINT_TEXT}</span>
      </div>
    </div>
  );
}