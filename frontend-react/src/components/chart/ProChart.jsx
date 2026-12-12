import { useRef, useEffect, useState, useCallback } from 'react';
import {
  createChart,
  ColorType,
  LineStyle,
  CrosshairMode,
} from 'lightweight-charts';
import { formatPrice } from '../../utils/format.js';

const UP_COLOR = '#45e18c';
const DOWN_COLOR = '#ff5147';
const KIJUN_COLOR = '#388eff';
const EMA65_COLOR = '#f4d03f';
const CHIKOU_COLOR = '#ffffff';
const ST_UP_COLOR = '#45e18c';
const ST_DOWN_COLOR = '#ff5147';
const SMA50_COLOR = '#8b5cf6';
const SMA200_COLOR = '#f43f5e';
const PIVOT_COLOR = '#a855f7';
const ENTRY_COLOR = '#bb86fc';
const SL_COLOR = '#ff5147';
const TP_COLOR = '#45e18c';

const NAMES = { US500: 'US500', UK100: 'UK100', EURUSD: 'EUR/USD', USDJPY: 'USD/JPY', GOLD: 'GOLD' };

const RANGE_OPTIONS = [
  { label: '1M', bars: 21 },
  { label: '3M', bars: 63 },
  { label: '6M', bars: 126 },
  { label: '1R', bars: 252 },
  { label: 'WSZYSTKO', bars: Infinity },
];

export default function ProChart({ instrument, ichi, chart, signal }) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const [initialized, setInitialized] = useState(false);

  useEffect(() => {
    if (!containerRef.current || chartRef.current) return;
    const ch = createChart(containerRef.current, {
      layout: { background: { type: ColorType.Solid, color: '#0e0d0d' }, textColor: '#d0c8c8' },
      grid: { vertLines: { color: '#1a1a1a' }, horzLines: { color: '#1a1a1a' } },
      width: containerRef.clientWidth || 900,
      height: Math.max(containerRef.clientHeight || 560, 560),
      rightPriceScale: { scaleMargins: { top: 0.15, bottom: 0.15 }, borderVisible: false },
      timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false },
      crosshair: { mode: CrosshairMode.Normal, vertLine: { color: '#388eff', width: 1, style: LineStyle.Dashed }, horzLine: { color: '#388eff', width: 1, style: LineStyle.Dashed } },
      handleScroll: true,
      handlePinch: true,
    });
    chartRef.current = ch;
    setInitialized(true);

    const ro = new ResizeObserver((entries) => {
      for (const e of entries) {
        const { width, height } = e.contentRect;
        ch.applyOptions({ width, height: Math.max(height, 560) });
      }
    });
    ro.observe(containerRef.current);
    return () => ro.disconnect();
  }, []);

  const setRange = useCallback((bars) => {
    if (!chartRef.current) return;
    if (bars === Infinity) { chartRef.current.timeScale().setVisibleRange({}); }
  }, []);

  const decimals = chart?.decimals ?? 2;
  const candles = chart?.candles ?? [];
  const ohlc = candles.map((c) => ({ time: c.time, open: c.o, high: c.h, low: c.l, close: c.c }));

  useEffect(() => {
    if (!chartRef.current || !initialized || candles.length === 0) return;
    const ch = chartRef.current;

    const candleSeries = ch.getCandlestickSeries?.() || ch.addCandlestickSeries({
      upColor: UP_COLOR, downColor: DOWN_COLOR, borderVisible: true, wickUpColor: UP_COLOR, wickDownColor: DOWN_COLOR,
    });
    candleSeries.setData(ohlc);

    const seriesMap = new Map();
    const ensureLine = (id, color, lineWidth = 1, lineStyle = LineStyle.Solid) => {
      if (seriesMap.has(id)) return seriesMap.get(id);
      const s = ch.addLineSeries({ color, lineWidth, lineStyle, priceScaleId: 'right' });
      seriesMap.set(id, s);
      return s;
    };

    const sma50 = ensureLine('sma50', SMA50_COLOR, 1, LineStyle.Solid);
    const sma200 = ensureLine('sma200', SMA200_COLOR, 1, LineStyle.Solid);
    const kijun = ensureLine('kijun', KIJUN_COLOR, 1.5, LineStyle.Solid);
    const ema65 = ensureLine('ema65', EMA65_COLOR, 1.5, LineStyle.Solid);
    const chikou = ensureLine('chikou', CHIKOU_COLOR, 1, LineStyle.Dashed);
    const supertrend = ensureLine('supertrend', ST_UP_COLOR, 1.5, LineStyle.Solid);

    const sma50Data = candles.map((c) => c.sma50 != null ? { time: c.time, value: c.sma50 } : null).filter(Boolean);
    const sma200Data = candles.map((c) => c.sma200 != null ? { time: c.time, value: c.sma200 } : null).filter(Boolean);
    const kijunData = ichi?.series?.kijun ? ichi.series.times.map((t, i) => ({ time: t, value: ichi.series.kijun[i] })).filter((d) => d.value != null) : [];
    const ema65Data = ichi?.series?.ema65 ? ichi.series.times.map((t, i) => ({ time: t, value: ichi.series.ema65[i] })).filter((d) => d.value != null) : [];
    const chikouData = ichi?.series?.chikou ? ichi.series.times.map((t, i) => ({ time: t, value: ichi.series.chikou[i] })).filter((d) => d.value != null) : [];
    const stData = ichi?.series?.supertrend ? ichi.series.times.map((t, i) => ({ time: t, value: ichi.series.supertrend[i] })).filter((d) => d.value != null) : [];
    const stDir = ichi?.series?.supertrend_dir || [];

    sma50.setData(sma50Data);
    sma200.setData(sma200Data);
    kijun.setData(kijunData);
    ema65.setData(ema65Data);
    chikou.setData(chikouData);

    const stColored = stData.map((d, i) => ({ time: d.time, value: d.value, color: (stDir[i] || 1) >= 0 ? ST_UP_COLOR : ST_DOWN_COLOR }));
    supertrend.setData(stColored);

    if (signal) {
      if (signal.entry != null) ch.createPriceLine({ price: signal.entry, color: ENTRY_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'Wejście' });
      if (signal.stop != null) ch.createPriceLine({ price: signal.stop, color: SL_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'SL' });
      if (signal.target != null) ch.createPriceLine({ price: signal.target, color: TP_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'TP' });
    }
  }, [chart, ichi, signal, initialized, decimals]);

  return (
    <div className="pro-chart-wrapper" style={{ width: '100%', minHeight: '560px' }}>
      <div className="pro-chart-toolbar" style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8, flexWrap: 'wrap' }}>
        <div className="pro-chart-range" style={{ display: 'flex', gap: 4 }}>
          {RANGE_OPTIONS.map((opt) => (
            <button key={opt.label} type="button" className="pro-chart-range-btn" onClick={() => setRange(opt.bars)}>
              {opt.label}
            </button>
          ))}
          <button type="button" className="pro-chart-range-btn pro-chart-range-btn--reset" onClick={() => setRange(Infinity)}>
            Resetuj widok
          </button>
        </div>
      </div>
      <div ref={containerRef} className="pro-chart-container" style={{ height: '70vh', minHeight: '560px', width: '100%', background: '#0e0d0d' }} />
    </div>
  );
}