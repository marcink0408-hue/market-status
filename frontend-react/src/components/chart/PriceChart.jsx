import { useRef, useState, useEffect, useCallback, useMemo } from 'react';
import ReactECharts from 'echarts-for-react';
import { formatPrice } from '../../utils/format.js';
import { LIFECYCLE, TERMINAL_STATUSES } from '../../types/contract.js';

const UP = '#45e18c'; const DOWN = '#ff5147'; const ENTRY = '#bb86fc'; const SL = '#ff5147'; const TP = '#45e18c';
const NAMES = { US500: 'US500', UK100: 'UK100', EURUSD: 'EUR/USD', USDJPY: 'USD/JPY', GOLD: 'GOLD' };
const LBL = { entry: 'Wejście', stop: 'Stop Loss', target: 'Take Profit' };

function nameXtb(x) { return NAMES[x] || x; }

function isActive(s) {
  if (!s) return false;
  const st = s.lifecycle_status || s.status || LIFECYCLE.CANDIDATE;
  if (TERMINAL_STATUSES.has(st)) return false;
  const es = s.status;
  return es !== 'TP' && es !== 'SL' && es !== 'EXPIRED' && es !== 'INVALIDATED' && es !== 'CLOSED';
}

export default function PriceChart({ chart, signal, loading, error, symbol, timeframe = 'D1', dataReliable = true }) {
  const ref = useRef(null); const [sz, setSz] = useState({ w: 0, h: 0 });
  const candles = (chart && chart.candles) || [];
  const avail = Boolean(chart && chart.candles && chart.candles.length > 0);
  const reliable = dataReliable;
  const err = chart ? chart.error : error;
  const iname = chart ? chart.instrument_name : symbol;
  const data = useMemo(() => avail ? candles.map((c) => [c.time, c.o, c.c, c.h, c.l]) : [], [avail, candles]);
  const act = isActive(signal);
  const eLvl = act && signal.entry != null ? signal.entry : null;
  const sLvl = act && (signal.stop_loss ?? signal.stop) != null ? (signal.stop_loss ?? signal.stop) : null;
  const tLvl = act && (signal.tp1 ?? signal.take_profit ?? signal.target) != null ? (signal.tp1 ?? signal.take_profit ?? signal.target) : null;
  const measure = useCallback(() => {
    const el = ref.current; if (!el) return;
    const w = el.clientWidth || 0; const h = el.clientHeight || 0;
    if (w > 0 && h > 0 && (w !== sz.w || h !== sz.h)) setSz({ w, h });
  }, [sz.w, sz.h]);
  useEffect(() => { measure(); window.addEventListener('resize', measure); return () => window.removeEventListener('resize', measure); }, [measure]);

  const opt = useMemo(() => {
    const ml = [];
    if (eLvl != null) ml.push({ name: LBL.entry, yAxis: eLvl, lineStyle: { color: ENTRY, width: 2, type: 'dashed' }, label: { position: 'insideStart', color: ENTRY, fontWeight: 'bold', formatter: `Wejście: ${eLvl}` } });
    if (sLvl != null) ml.push({ name: LBL.stop, yAxis: sLvl, lineStyle: { color: SL, width: 2, type: 'dashed' }, label: { position: 'insideStart', color: SL, fontWeight: 'bold', formatter: `Stop Loss: ${sLvl}` } });
    if (tLvl != null) ml.push({ name: LBL.target, yAxis: tLvl, lineStyle: { color: TP, width: 2, type: 'dashed' }, label: { position: 'insideEnd', color: TP, fontWeight: 'bold', formatter: `Take Profit: ${tLvl}` } });
    const allP = candles.flatMap((c) => [c.o, c.h, c.l, c.c]);
    const mn = allP.length > 0 ? Math.min(...allP) : 0;
    const mx = allP.length > 0 ? Math.max(...allP) : 0;
    const pad = (mx - mn) * 0.1;
    return {
      backgroundColor: '#0e0d0d',
      textStyle: { color: '#e5e7eb', fontFamily: 'system-ui, sans-serif', fontSize: 12 },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', crossStyle: { color: '#71717a', width: 1, type: 'dashed' } },
        backgroundColor: 'rgba(14, 13, 13, 0.9)',
        borderColor: '#472321',
        borderWidth: 1,
        padding: 10,
        textStyle: { color: '#e5e7eb' },
        formatter: (p) => {
          if (!p || p.length === 0) return '';
          const d = p[0].data;
          if (!d) return '';
          const [t, o, cl, hi, lo] = d;
          const ch = cl - o;
          const chp = o !== 0 ? ((ch / o) * 100).toFixed(2) : 0;
          const chc = ch >= 0 ? UP : DOWN;
          const ud = cl >= o ? '▲' : '▼';
          return `<div style="min-width:140px"><div style="color:#e5e7eb">${t}</div><div>O:${o}</div><div>H:${hi}</div><div>L:${lo}</div><div>C:${cl}</div><div style="color:${chc}">${ud} ${chp}%</div></div>`;
        },
      },
      grid: { left: '8%', right: '8%', top: '15%', bottom: '20', containLabel: true, backgroundColor: '#0e0d0d' },
      xAxis: { type: 'category', data: candles.map((c) => c.time), boundaryGap: false, axisLine: { lineStyle: { color: '#71717a', width: 1 } }, axisTick: { show: false }, axisLabel: { color: '#a0a0a0', fontSize: 10 }, splitLine: { lineStyle: { color: '#2a2929' } }, minInterval: 1 },
      yAxis: { type: 'value', scale: true, axisLine: { lineStyle: { color: '#71717a', width: 1 } }, axisTick: { show: false }, axisLabel: { color: '#a0a0a0', fontSize: 10 }, splitLine: { lineStyle: { color: '#2a2929', type: 'dashed' } }, min: reliable && mn > 0 ? mn - pad : undefined, max: reliable && mx > 0 ? mx + pad : undefined },
      dataZoom: [{ type: 'slider', show: true, realtime: true, start: 0, end: 100, handleStyle: { color: '#d8132f' }, fillerColor: 'rgba(227,38,25,0.15)', backgroundColor: 'rgba(227,38,25,0.05)', borderColor: '#472321', textStyle: { color: '#a0a0a0', fontSize: 10 }, bottom: 30 }, { type: 'inside', realtime: true, zoomOnMouseWheel: true }],
      series: [{ name: iname || symbol, type: 'candlestick', data: data,
        itemStyle: { color: UP, color0: DOWN, borderColor: UP, borderColor0: DOWN },
        markLine: ml.length > 0 ? { silent: false, data: ml, label: { position: 'insideStart', color: '#fff', fontSize: 11 } } : undefined,
        encode: { x: 0, y: [1, 2, 3, 4], itemName: 0 } }],
    };
  }, [data, candles, eLvl, sLvl, tLvl, reliable, iname, symbol, timeframe, avail]);

  if (!avail) {
    const det = err || error || 'Brak danych wykresu.';
    return (
      <div ref={ref} className="chart-panel chart-empty" style={{ width: '100%', height: sz.h > 0 ? sz.h : 360, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#9ca3af', background: '#0e0d0d' }}>
        <p>Wykres niedostępny.</p>
        <p className="muted">{det}</p>
        {!reliable && <p className="muted">Dane tego instrumentu są oznaczone jako niewiarygodne — wykres nie jest wyświetlany.</p>}
      </div>
    );
  }

  if (loading) {
    return (
      <div ref={ref} className="chart-panel chart-loading" style={{ width: '100%', height: sz.h > 0 ? sz.h : 360, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#9ca3af', background: '#0e0d0d' }}>
        <p>Ładowanie danych wykresu...</p>
      </div>
    );
  }

  const title = signal ? `Wykres — ${nameXtb(signal.xtb_symbol || signal.symbol || symbol)} (${timeframe})` : `Wykres — ${nameXtb(symbol)} (${timeframe})`;
  const actInfo = act ? <span className="badge badge-active">Sygnał aktywny — poziomy z sygnału (Entry / SL / TP)</span> : <span className="badge badge-inactive">Sygnał nieaktywny / zakończony — poziomy nie są pokazywane</span>;
  const relInfo = !reliable ? <span className="badge badge-inactive" style={{ color: '#ff5147' }}>UWAGA: dane niewiarygodne — wyświetlanie wyłącznie w celach diagnostycznych</span> : null;

  return (
    <div className="price-chart" style={{ width: '100%', height: sz.h > 0 ? sz.h : 600, position: 'relative', background: '#0e0d0d', minHeight: 520 }}>
      <div className="chart-header" style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
        <h3 className="chart-title" style={{ margin: 0, fontSize: 14 }}>{title}</h3>
        <span className="chart-timeframe">{timeframe}</span>
        {actInfo}
        {relInfo}
      </div>
      <div ref={ref} className="chart-container" style={{ width: '100%', height: sz.h > 0 ? sz.h : 600, minHeight: 520 }}>
        <ReactECharts option={opt} style={{ width: '100%', height: '100' }} opts={{ renderer: 'svg' }} />
      </div>
    </div>
  );
}