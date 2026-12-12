import { useRef, useEffect, useState, useCallback } from 'react';
import {
  createChart,
  ColorType,
  LineStyle,
  CrosshairMode,
} from 'lightweight-charts';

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
const CLOSE_COLOR = '#ffffff';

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
  const seriesRef = useRef(null);
  const priceLinesRef = useRef([]);
  const [chartError, setChartError] = useState(null);
  const [initialized, setInitialized] = useState(false);

  const clearPriceLines = useCallback(() => {
    const candle = seriesRef.current && seriesRef.current.candle;
    if (!candle) return;
    priceLinesRef.current.forEach((pl) => { try { candle.removePriceLine(pl); } catch { /* ignore */ } });
    priceLinesRef.current = [];
  }, []);

  useEffect(() => {
    if (!containerRef.current || chartRef.current) return;
    try {
      const ch = createChart(containerRef.current, {
        layout: { background: { type: ColorType.Solid, color: '#0e0d0d' }, textColor: '#d0c8c8' },
        grid: { vertLines: { color: '#1a1a1a' }, horzLines: { color: '#1a1a1a' } },
        width: containerRef.clientWidth || 900,
        height: Math.max(containerRef.clientHeight || 560, 560),
        rightPriceScale: { scaleMargins: { top: 0.15, bottom: 0.15 }, borderVisible: false },
        timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false },
        crosshair: {
          mode: CrosshairMode.Normal,
          vertLine: { color: '#388eff', width: 1, style: LineStyle.Dashed },
          horzLine: { color: '#388eff', width: 1, style: LineStyle.Dashed },
        },
        handleScroll: true,
        handlePinch: true,
      });
      chartRef.current = ch;
      const candle = ch.addCandlestickSeries({
        upColor: UP_COLOR, downColor: DOWN_COLOR, borderVisible: true,
        wickUpColor: UP_COLOR, wickDownColor: DOWN_COLOR,
      });
      seriesRef.current = {
        candle,
        sma50: ch.addLineSeries({ color: SMA50_COLOR, lineWidth: 1, lineStyle: LineStyle.Solid, priceScaleId: 'right' }),
        sma200: ch.addLineSeries({ color: SMA200_COLOR, lineWidth: 1, lineStyle: LineStyle.Solid, priceScaleId: 'right' }),
        kijun: ch.addLineSeries({ color: KIJUN_COLOR, lineWidth: 1.5, lineStyle: LineStyle.Solid, priceScaleId: 'right' }),
        ema65: ch.addLineSeries({ color: EMA65_COLOR, lineWidth: 1.5, lineStyle: LineStyle.Solid, priceScaleId: 'right' }),
        chikou: ch.addLineSeries({ color: CHIKOU_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, priceScaleId: 'right' }),
        supertrend: ch.addLineSeries({ color: ST_UP_COLOR, lineWidth: 1.5, lineStyle: LineStyle.Solid, priceScaleId: 'right' }),
      };
      const ro = new ResizeObserver((entries) => {
        for (const e of entries) {
          const { width, height } = e.contentRect;
          ch.applyOptions({ width, height: Math.max(height, 560) });
        }
      });
      ro.observe(containerRef.current);
      setInitialized(true);
      setChartError(null);
      return () => {
        ro.disconnect();
        try { ch.remove(); } catch { /* ignore */ }
        chartRef.current = null;
        seriesRef.current = null;
        priceLinesRef.current = [];
        setInitialized(false);
      };
    } catch (err) {
      setChartError(err && err.message ? err.message : 'Nie udało się zainicjalizować wykresu.');
      chartRef.current = null;
      seriesRef.current = null;
      priceLinesRef.current = [];
      setInitialized(false);
    }
  }, []);

  useEffect(() => {
    if (!chartRef.current || !initialized || !seriesRef.current) return;
    try {
      const ch = chartRef.current;
      const s = seriesRef.current;
      const candles = (chart && chart.candles) || [];
      const ohlc = candles.map((c) => ({ time: c.time, open: c.o, high: c.h, low: c.l, close: c.c }));
      s.candle.setData(ohlc);
      const times = (ichi && ichi.series && ichi.series.times) || [];
      const getSeriesData = (key) => {
        const arr = (ichi && ichi.series && ichi.series[key]) || [];
        return times.map((t, i) => ({ time: t, value: arr[i] != null ? arr[i] : null })).filter((d) => d.value != null);
      };
      const sma50Data = candles.map((c) => c.sma50 != null ? { time: c.time, value: c.sma50 } : null).filter(Boolean);
      const sma200Data = candles.map((c) => c.sma200 != null ? { time: c.time, value: c.sma200 } : null).filter(Boolean);
      s.sma50.setData(sma50Data);
      s.sma200.setData(sma200Data);
      s.kijun.setData(getSeriesData('kijun'));
      s.ema65.setData(getSeriesData('ema65'));
      s.chikou.setData(getSeriesData('chikou'));
      const stData = getSeriesData('supertrend');
      const stDir = (ichi && ichi.series && ichi.series.supertrend_dir) || [];
      const stColored = stData.map((d, i) => ({
        time: d.time, value: d.value,
        color: (stDir[i] || 1) >= 0 ? ST_UP_COLOR : ST_DOWN_COLOR,
      }));
      s.supertrend.setData(stColored);
      clearPriceLines();
      if (signal) {
        if (signal.entry != null) { const pl = s.candle.createPriceLine({ price: signal.entry, color: ENTRY_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'Wejście' }); priceLinesRef.current.push(pl); }
        if (signal.stop != null) { const pl = s.candle.createPriceLine({ price: signal.stop, color: SL_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'SL' }); priceLinesRef.current.push(pl); }
        if (signal.target != null) { const pl = s.candle.createPriceLine({ price: signal.target, color: TP_COLOR, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'TP' }); priceLinesRef.current.push(pl); }
      }
      const ichiDir = (ichi && ichi.direction) || 'NONE';
      const ichiStage = Number(ichi && ichi.stage) || 0;
      const order = (ichi && ichi.order) || {};
      if (ichiStage === 4 && order.entry != null && candles.length > 0) {
        const last = candles[candles.length - 1];
        const up = ichiDir === 'LONG';
        s.candle.setMarkers([{ time: last.time, position: up ? 'below' : 'above', color: up ? UP_COLOR : DOWN_COLOR, shape: up ? 'arrowUp' : 'arrowDown' }]);
      } else {
        s.candle.setMarkers([]);
      }
      try { ch.timeScale().fitContent(); } catch { /* fitContent opcjonalne */ }
      setChartError(null);
    } catch (err) {
      setChartError(err && err.message ? err.message : 'Wystąpił błąd podczas renderowania wykresu.');
    }
  }, [chart, ichi, signal, initialized, clearPriceLines]);

  const decimals = (chart && chart.decimals) != null ? chart.decimals : 2;
  const candles = (chart && chart.candles) || [];

  if (chartError) {
    return (
      <div className="pro-chart-wrapper" style={{ width: '100%', minHeight: '560px', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', color: '#ff766c', padding: 16 }}>
        <h3 style={{ margin: '0 0 8px 0', fontSize: '1rem', fontWeight: 900, color: '#ff5147' }}>Błąd wykresu</h3>
        <p style={{ margin: '0 0 12px 0', fontSize: '0.85rem', color: '#b8b2b2' }}>{chartError}</p>
        <button type="button" onClick={() => { setChartError(null); }} className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded" style={{ fontSize: '0.85rem' }}>Spróbuj ponownie</button>
      </div>
    );
  }

  if (!initialized || !chartRef.current || candles.length === 0) {
    return (
      <div className="pro-chart-wrapper" style={{ width: '100%', minHeight: '560px', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#b8b2b2' }}>
        <p>Brak danych wykresu.</p>
        <p style={{ marginTop: 4, fontSize: '0.8rem', color: '#8d8282' }}>Brak świec D1 do wyświetlenia.</p>
      </div>
    );
  }

  const setRange = useCallback((bars) => {
    if (!chartRef.current) return;
    if (bars === Infinity) { chartRef.current.timeScale().setVisibleRange({}); }
  }, []);

  return (
    <div className="pro-chart-wrapper" style={{ width: '100%', minHeight: '560px' }}>
      <div className="pro-chart-toolbar" style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8, flexWrap: 'wrap' }}>
        <div className="pro-chart-range" style={{ display: 'flex', gap: 4 }}>
          {RANGE_OPTIONS.map((opt) => (
            <button key={opt.label} type="button" className="pro-chart-range-btn" onClick={() => setRange(opt.bars)}>{opt.label}</button>
          ))}
          <button type="button" className="pro-chart-range-btn pro-chart-range-btn--reset" onClick={() => setRange(Infinity)}>Resetuj widok</button>
        </div>
      </div>
      <div ref={containerRef} className="pro-chart-container" style={{ height: '70vh', minHeight: '560px', width: '100%', background: '#0e0d0d' }} />
    </div>
  );
}
