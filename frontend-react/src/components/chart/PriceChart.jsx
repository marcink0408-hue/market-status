import { useRef, useState, useEffect, useCallback, useMemo } from 'react';
import ReactECharts from 'echarts-for-react';
import { formatPrice } from '../../utils/format.js';
import { LIFECYCLE, TERMINAL_STATUSES } from '../../types/contract.js';

const UP = '#45e18c'; const DOWN = '#ff5147'; const ENTRY = '#bb86fc'; const SL = '#ff5147'; const TP = '#45e18c';
const EMA9_COLOR = '#f97316';      // EMA 9 — pomarańczowa
const EMA107_COLOR = '#388eff';    // EMA 107 — niebieska
const EMA200_COLOR = '#fbbf24';    // EMA 200 — żółta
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

  // Wskaźniki z chart JSON (te same co w maszynie stanów backend)
  const ema200 = (chart && chart.ema200) || [];
  const ema9 = (chart && chart.ema9) || [];
  const ema107 = (chart && chart.ema107) || [];
  const supertrend = (chart && chart.supertrend) || [];
  const supertrendDir = (chart && chart.supertrend_direction) || [];
  const emaCrossovers = (chart && chart.ema_crossovers) || [];
  const data = useMemo(() => avail ? candles.map((c) => [c.time, c.o, c.c, c.l, c.h]) : [], [avail, candles]);
  // Serie EMA (jeden punkt per świeca, wartości z backendu — frontend nie przelicza)
  const ema9Series = useMemo(() => {
    if (!avail || ema9.length === 0) return [];
    return candles.map((c, i) => [c.time, ema9[i] != null ? ema9[i] : null]);
  }, [avail, candles, ema9]);
  const ema107Series = useMemo(() => {
    if (!avail || ema107.length === 0) return [];
    return candles.map((c, i) => [c.time, ema107[i] != null ? ema107[i] : null]);
  }, [avail, candles, ema107]);
  const ema200Series = useMemo(() => {
    if (!avail || ema200.length === 0) return [];
    return candles.map((c, i) => [c.time, ema200[i] != null ? ema200[i] : null]);
  }, [avail, candles, ema200]);

  // Wartość wskaźnika uznaje się za oczywisty outlier (błędne dane w pliku
  // wykresu) gdy odchyla się od ceny zamknięcia o więcej niż 50%. Takie punkty
  // są pomijane przy rysowaniu i przy doborze skali, aby nie zdeformować wykresu
  // (np. SuperTrend stale 1056 przy cenie ok. 3700).
  const isIndicatorOutlier = useCallback((value, close) => {
    if (value == null || close == null || close === 0) return true;
    return Math.abs(value - close) / close > 0.5;
  }, []);

  // Serie SuperTrend z rozdzieleniem na segmenty bullish/bearish (brak pionowych skoków)
  const supertrendSeries = useMemo(() => {
    if (!avail || supertrend.length === 0 || supertrendDir.length === 0) return { bullish: [], bearish: [] };
    const bullish = [];
    const bearish = [];
    let currentSegment = null;
    candles.forEach((c, i) => {
      const st = supertrend[i];
      const dir = supertrendDir[i];
      if (st == null) return;
      if (isIndicatorOutlier(st, c.c)) return;
      const segmentDir = dir === 1 ? 'bullish' : dir === -1 ? 'bearish' : null;
      if (!segmentDir) return;
      const point = [c.time, st];
      if (currentSegment === null || currentSegment.dir !== segmentDir) {
        if (currentSegment !== null) {
          (currentSegment.dir === 'bullish' ? bullish : bearish).push(currentSegment.points);
        }
        currentSegment = { dir: segmentDir, points: [point] };
      } else {
        currentSegment.points.push(point);
      }
    });
    if (currentSegment !== null) {
      (currentSegment.dir === 'bullish' ? bullish : bearish).push(currentSegment.points);
    }
    return { bullish, bearish };
  }, [avail, candles, supertrend, supertrendDir, isIndicatorOutlier]);

  // Znaczniki przecięć EMA 9/107
  const crossoverMarkers = useMemo(() => {
    if (!avail || emaCrossovers.length === 0) return [];
    return emaCrossovers.map((x) => ({
      coord: [x.time, x.close],
      type: x.type,
      value: x.close,
    }));
  }, [avail, emaCrossovers]);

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

  // Znaczniki przecięć EMA 9/107 (dla ECharts)
  const crossoverMarkersEcharts = useMemo(() => {
    if (!avail || emaCrossovers.length === 0) return [];
    return emaCrossovers.map((m) => ({
      value: [m.time, m.close],
      symbol: m.type === 'bullish' ? 'triangle' : 'triangleDown',
      symbolSize: 10,
      symbolRotate: m.type === 'bullish' ? 0 : 180,
      itemStyle: { color: m.type === 'bullish' ? UP : DOWN },
      label: {
        show: true,
        formatter: m.type === 'bullish' ? 'EMA 9↑/107' : 'EMA 9↓/107',
        color: m.type === 'bullish' ? UP : DOWN,
        fontWeight: 'bold',
        fontSize: 10,
        position: m.type === 'bullish' ? 'bottom' : 'top',
      },
    }));
  }, [avail, emaCrossovers]);

  const opt = useMemo(() => {
    const ml = [];
    if (eLvl != null) ml.push({ name: LBL.entry, yAxis: eLvl, lineStyle: { color: ENTRY, width: 2, type: 'dashed' }, label: { position: 'insideStart', color: ENTRY, fontWeight: 'bold', formatter: `Wejście: ${eLvl}` } });
    if (sLvl != null) ml.push({ name: LBL.stop, yAxis: sLvl, lineStyle: { color: SL, width: 2, type: 'dashed' }, label: { position: 'insideStart', color: SL, fontWeight: 'bold', formatter: `Stop Loss: ${sLvl}` } });
    if (tLvl != null) ml.push({ name: LBL.target, yAxis: tLvl, lineStyle: { color: TP, width: 2, type: 'dashed' }, label: { position: 'insideEnd', color: TP, fontWeight: 'bold', formatter: `Take Profit: ${tLvl}` } });
    // Oś Y nie ma sztywnego min/max wyliczanego na całym zbiorze danych.
    // ECharts z `scale: true` automatycznie dopasowuje oś Y do widocznych
    // świec po każdym zoomie/przesunięciu, więc przybliżenie nie spłaszcza
    // świec. Wskaźniki (EMA, SuperTrend) są rysowane w tej samej skali;
    // oczywiste outliery (np. błędny SuperTrend) są pomijane powyżej, więc
    // nie deformują osi cenowej.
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
          const datum = p[0].data;
          let idx = -1;
          if (datum && datum[0] != null) {
            const timeStr = String(datum[0]);
            idx = candles.findIndex((c) => c.time === timeStr);
          }
          const d = datum || [];
          const [t, o, cl, lo, hi] = d;
          const ch = cl - o;
          const chp = o !== 0 ? ((ch / o) * 100).toFixed(2) : 0;
          const chc = ch >= 0 ? UP : DOWN;
          const ud = cl >= o ? '▲' : '▼';
          let html = `<div style="min-width:160px"><div style="color:#e5e7eb">${t}</div><div>O:${o}</div><div>H:${hi}</div><div>L:${lo}</div><div>C:${cl}</div><div style="color:${chc}">${ud} ${chp}%</div>`;
          if (idx >= 0) {
            const e200 = ema200[idx] != null ? ema200[idx] : null;
            const e9 = ema9[idx] != null ? ema9[idx] : null;
            const e107 = ema107[idx] != null ? ema107[idx] : null;
            const st = supertrend[idx] != null ? supertrend[idx] : null;
            const std = supertrendDir[idx] != null ? (supertrendDir[idx] === 1 ? 'bullish' : supertrendDir[idx] === -1 ? 'bearish' : '—') : '—';
            html += `<div style="border-top:1px solid #374151; margin-top:6px; padding-top:6px; font-size:11px">`;
            html += `<div>Wolumen: ${candles[idx] && candles[idx].volume != null ? candles[idx].volume : '—'}</div>`;
            html += `<div>EMA 200: ${e200 != null ? e200.toFixed(2) : '—'}</div>`;
            html += `<div>EMA 9: ${e9 != null ? e9.toFixed(2) : '—'}</div>`;
            html += `<div>EMA 107: ${e107 != null ? e107.toFixed(2) : '—'}</div>`;
            html += `<div>SuperTrend: ${st != null ? st.toFixed(2) : '—'}</div>`;
            html += `<div>ST kierunek: ${std}</div>`;
            html += `</div>`;
          }
          html += `</div>`;
          return html;
        },
      },
      grid: { left: '8%', right: '8%', top: '15%', bottom: '20', containLabel: true, backgroundColor: '#0e0d0d' },
      xAxis: { type: 'category', data: candles.map((c) => c.time), boundaryGap: false, axisLine: { lineStyle: { color: '#71717a', width: 1 } }, axisTick: { show: false }, axisLabel: { color: '#a0a0a0', fontSize: 10 }, splitLine: { lineStyle: { color: '#2a2929' } }, minInterval: 1 },
      yAxis: { type: 'value', scale: true, axisLine: { lineStyle: { color: '#71717a', width: 1 } }, axisTick: { show: false }, axisLabel: { color: '#a0a0a0', fontSize: 10 }, splitLine: { lineStyle: { color: '#2a2929', type: 'dashed' } } },
      dataZoom: [{ type: 'inside', realtime: true, zoomOnMouseWheel: true }],
      series: [
        { name: iname || symbol, type: 'candlestick', data: data,
          itemStyle: { color: UP, color0: DOWN, borderColor: UP, borderColor0: DOWN },
          markLine: ml.length > 0 ? { silent: false, data: ml, label: { position: 'insideStart', color: '#fff', fontSize: 11 } } : undefined,
          encode: { x: 0, y: [1, 2, 3, 4], itemName: 0 } },
        // EMA 9 — pomarańczowa linia
        ...(ema9Series.length > 0 ? [{
          name: 'EMA 9',
          type: 'line',
          data: ema9Series,
          showSymbol: false,
          lineStyle: { color: EMA9_COLOR, width: 2 },
          smooth: false,
          z: 5,
        }] : []),
        // EMA 107 — niebieska linia
        ...(ema107Series.length > 0 ? [{
          name: 'EMA 107',
          type: 'line',
          data: ema107Series,
          showSymbol: false,
          lineStyle: { color: EMA107_COLOR, width: 2 },
          smooth: false,
          z: 5,
        }] : []),
        // EMA 200 — żółta linia
        ...(ema200Series.length > 0 ? [{
          name: 'EMA 200',
          type: 'line',
          data: ema200Series,
          showSymbol: false,
          lineStyle: { color: EMA200_COLOR, width: 2 },
          smooth: false,
          z: 5,
        }] : []),
        // SuperTrend bullish — zielone segmenty
        ...(supertrendSeries.bullish.length > 0 ? [{
          name: 'SuperTrend (bullish)',
          type: 'line',
          data: supertrendSeries.bullish.flat(),
          showSymbol: false,
          lineStyle: { color: UP, width: 2, type: 'solid' },
          smooth: false,
          z: 6,
        }] : []),
        // SuperTrend bearish — czerwone segmenty
        ...(supertrendSeries.bearish.length > 0 ? [{
          name: 'SuperTrend (bearish)',
          type: 'line',
          data: supertrendSeries.bearish.flat(),
          showSymbol: false,
          lineStyle: { color: DOWN, width: 2, type: 'solid' },
          smooth: false,
          z: 6,
        }] : []),
        // Markery przecięć EMA 9/107
        ...(crossoverMarkersEcharts.length > 0 ? [{
          name: 'Przecięcia EMA 9/107',
          type: 'scatter',
          data: crossoverMarkersEcharts,
          symbolSize: 12,
          z: 10,
        }] : []),
      ],
    };
  }, [data, candles, eLvl, sLvl, tLvl, reliable, iname, symbol, timeframe, avail, ema9Series, ema107Series, ema200Series, supertrendSeries, crossoverMarkersEcharts, ema200, ema9, ema107, supertrend, supertrendDir]);

  if (!avail) {
    const det = err || error || 'Brak danych wykresu.';
    return (
      <div ref={ref} className="chart-panel chart-empty" style={{ width: '100%', height: sz.h > 0 ? sz.h : 360, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#9ca3af', background: '#0e0d0d' }}>
        <p>Wykres niedostępny.</p>
        <p className="muted">{det}</p>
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
        <ReactECharts option={opt} style={{ width: '100%', height: '100%' }} opts={{ renderer: 'svg' }} />
      </div>
    </div>
  );
}