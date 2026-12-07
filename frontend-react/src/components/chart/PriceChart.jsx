import { useRef, useState, useEffect } from 'react';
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

function symbolKey(signal) {
  if (!signal) return 'eurusd';
  return String(signal.xtb_symbol || signal.symbol || 'eurusd').toLowerCase();
}

function fmtPrice(symbol, v, context) {
  if (v == null) return '—';
  return formatPrice(symbol, v, context);
}

function formatSymbolNameFromSignal(signal) {
  if (!signal) return '—';
  const xtb = signal.xtb_symbol || signal.symbol || '—';
  return NAMES[xtb] || xtb;
}

export default function PriceChart({ chart, signal, loading, error }) {
  const containerRef = useRef(null);
  const [dimensions, setDimensions] = useState({ w: 700, h: 360 });

  useEffect(() => {
    const resize = () => {
      if (!containerRef.current) return;
      const { clientWidth: w, clientHeight: h } = containerRef.current;
      setDimensions({ w: Math.max(w, 400), h: Math.max(h, 300) });
    };
    resize();
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, []);

  if (loading) {
    return (
      <div className="chart-panel chart-loading"><p>Ładowanie wykresu...</p></div>
    );
  }

  if (error) {
    return (
      <div className="chart-panel chart-error">
        <p>Brak danych wykresu.</p>
        <p className="chart-error-detail">{error}</p>
      </div>
    );
  }

  if (!chart || !chart.candles || chart.candles.length === 0) {
    return (
      <div className="chart-panel chart-empty">
        <p>Brak danych wykresu.</p>
        <p className="chart-error-detail">Brak świec D1 do wyświetlenia.</p>
      </div>
    );
  }

  const candles = chart.candles.slice(-120);
  if (candles.length === 0) {
    return (
      <div className="chart-panel chart-empty">
        <p>Brak danych wykresu.</p>
        <p className="chart-error-detail">Brak świec D1 do wyświetlenia.</p>
      </div>
    );
  }

  const symbol = symbolKey(signal);
  const { w, h } = dimensions;
  const pad = { left: 45, right: 120, top: 25, bottom: 35 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  let minY = Infinity;
  let maxY = -Infinity;
  const allLevels = [];

  candles.forEach((c) => {
    if (c.l != null && c.l < minY) minY = c.l;
    if (c.h != null && c.h > maxY) maxY = c.h;
    if (c.c != null) {
      if (c.c < minY) minY = c.c;
      if (c.c > maxY) maxY = c.c;
    }
  });

  const hasSignal = signal && signal.entry != null;
  let entryY = null, slY = null, tpY = null;
  if (hasSignal) {
    entryY = signal.entry;
    slY = signal.stop != null ? signal.stop : null;
    tpY = signal.target != null ? signal.target : null;
    [entryY, slY, tpY].forEach((v) => {
      if (v != null) {
        if (v < minY) minY = v;
        if (v > maxY) maxY = v;
        allLevels.push({ v, label: v === entryY ? 'Wejście' : v === slY ? 'SL' : 'TP' });
      }
    });
  }

  const range = maxY - minY;
  const padPct = 0.08;
  const yMin = minY - range * padPct;
  const yMax = maxY + range * padPct;
  const yScale = plotH / (yMax - yMin);

  const yTicks = 5;
  const yStep = (yMax - yMin) / yTicks;

  const xStep = Math.max(1, Math.floor(candles.length / 6));
  const xDates = candles.filter((_, i) => i % xStep === 0 || i === candles.length - 1);

  const xFor = (i) => pad.left + (i / (candles.length - 1)) * plotW;
  const yFor = (val) => pad.top + (yMax - val) * yScale;

  const candleWidth = Math.max(1, Math.min(6, plotW / candles.length * 0.6));
  let svgCandles = '';
  let svgEma20 = '';
  let svgEma50 = '';
  let svgDcUp = '';
  let svgDcLow = '';

  candles.forEach((c, i) => {
    const x = xFor(i);
    const openY = yFor(c.o);
    const closeY = yFor(c.c);
    const highY = yFor(c.h);
    const lowY = yFor(c.l);
    const isUp = c.c >= c.o;

    svgCandles += `<line x1="${x}" y1="${highY}" x2="${x}" y2="${lowY}" stroke="${isUp ? UP_COLOR : DOWN_COLOR}" stroke-width="1" />`;

    const bodyTop = Math.min(openY, closeY);
    const bodyHeight = Math.max(1, Math.abs(closeY - openY));
    svgCandles += `<rect x="${x - candleWidth / 2}" y="${bodyTop}" width="${candleWidth}" height="${bodyHeight}" fill="${isUp ? UP_COLOR : DOWN_COLOR}" />`;

    if (c.ema20 != null) {
      const ey = yFor(c.ema20);
      svgEma20 += `${i === 0 ? 'M' : 'L'} ${x} ${ey} `;
    }
    if (c.ema50 != null) {
      const ey = yFor(c.ema50);
      svgEma50 += `${i === 0 ? 'M' : 'L'} ${x} ${ey} `;
    }
    if (c.donchian_upper != null) {
      const ey = yFor(c.donchian_upper);
      svgDcUp += `${i === 0 ? 'M' : 'L'} ${x} ${ey} `;
    }
    if (c.donchian_lower != null) {
      const ey = yFor(c.donchian_lower);
      svgDcLow += `${i === 0 ? 'M' : 'L'} ${x} ${ey} `;
    }
  });

  const lastCloseY = yFor(candles[candles.length - 1].c);
  let svgYLabels = '';

  let svgYGrid = '';
  for (let t = 0; t <= yTicks; t++) {
    const val = yMin + t * yStep;
    const yy = yFor(val);
    svgYLabels += `<text x="${pad.left - 8}" y="${yy + 4}" text-anchor="end" fill="#b8b2b2" font-size="10" font-family="system-ui">${fmtPrice(symbol, val, 'chart')}</text>`;
    svgYGrid += `<line x1="${pad.left}" y1="${yy}" x2="${pad.left + plotW}" y2="${yy}" stroke="#211818" stroke-width="1" />`;
  }

  let svgXLabels = '';
  xDates.forEach(({ time }) => {
    const i = candles.findIndex((c) => c.time === time);
    const xx = xFor(i);
    svgXLabels += `<text x="${xx}" y="${pad.top + plotH + 20}" text-anchor="middle" fill="#b8b2b2" font-size="10" font-family="system-ui">${time}</text>`;
  });

  let svgLevels = '';
  let svgLevelLabels = '';
  allLevels.forEach(({ v, label }) => {
    const yy = yFor(v);
    const color = label === 'SL' ? SL_COLOR : label === 'TP' ? TP_COLOR : ENTRY_COLOR;
    svgLevels += `<line x1="${pad.left}" y1="${yy}" x2="${pad.left + plotW}" y2="${yy}" stroke="${color}" stroke-width="1.5" stroke-dasharray="6,4" />`;
    svgLevelLabels += `<text x="${pad.left + plotW + 8}" y="${yy + 4}" fill="${color}" font-size="11" font-weight="800" font-family="system-ui">${label} ${fmtPrice(symbol, v, 'chart')}</text>`;
  });

  let svgCloseLine = '';
  let svgCloseLabel = '';
  if (lastCloseY != null) {
    svgCloseLine += `<line x1="${pad.left}" y1="${lastCloseY}" x2="${pad.left + plotW}" y2="${lastCloseY}" stroke="${CLOSE_COLOR}" stroke-width="1" stroke-dasharray="2,3" opacity="0.6" />`;
    svgCloseLabel += `<text x="${pad.left + plotW + 8}" y="${lastCloseY + 4}" fill="${CLOSE_COLOR}" font-size="10" font-family="system-ui">Ostatnie zamknięcie: ${fmtPrice(symbol, candles[candles.length - 1].c, 'chart')}</text>`;
  }

  const title = signal ? `Wykres — ${formatSymbolNameFromSignal(signal)} (D1)` : 'Wykres D1';

  return (
    <div className="price-chart-svg" style={{ width: '100%', height: h + 'px', position: 'relative' }}>
      <div className="svg-container" style={{ width: '100%', height: h + 'px', overflow: 'auto' }}>
        <svg
          width="100%"
          height="100%"
          viewBox={`0 0 ${w} ${h}`}
          preserveAspectRatio="xMidYMid meet"
          style={{ display: 'block', background: '#0e0d0d' }}
        >
          <defs>
            <style>{`
              .axis-text { fill: #b8b2b2; font-size: 10px; font-family: system-ui, sans-serif; }
              .level-text { font-size: 11px; font-weight: 800; font-family: system-ui, sans-serif; }
              .close-text { fill: #ffffff; font-size: 10px; font-family: system-ui, sans-serif; }
            `}</style>
          </defs>
          {svgYGrid ? <g dangerouslySetInnerHTML={{ __html: svgYGrid }} /> : null}
          {svgEma20 ? <path d={svgEma20} fill="none" stroke={EMA20_COLOR} strokeWidth={1.5} /> : null}
          {svgEma50 ? <path d={svgEma50} fill="none" stroke={EMA50_COLOR} strokeWidth={1.5} /> : null}
          {svgDcUp ? <path d={svgDcUp} fill="none" stroke={DC_COLOR} strokeWidth={1} strokeDasharray="4,4" opacity={0.7} /> : null}
          {svgDcLow ? <path d={svgDcLow} fill="none" stroke={DC_COLOR} strokeWidth={1} strokeDasharray="4,4" opacity={0.7} /> : null}
          <g dangerouslySetInnerHTML={{ __html: svgCandles }} />
          <g dangerouslySetInnerHTML={{ __html: svgLevels }} />
          {svgCloseLine ? <g dangerouslySetInnerHTML={{ __html: svgCloseLine }} /> : null}
          <g dangerouslySetInnerHTML={{ __html: svgYLabels }} />
          <g dangerouslySetInnerHTML={{ __html: svgXLabels }} />
          <g dangerouslySetInnerHTML={{ __html: svgLevelLabels }} />
          {svgCloseLabel ? <g dangerouslySetInnerHTML={{ __html: svgCloseLabel }} /> : null}
        </svg>
      </div>
      <div className="chart-caption" style={{ marginTop: 8 }}>
        {title} · Ceny z Yahoo są orientacyjne względem CFD XTB
      </div>
    </div>
  );
}
