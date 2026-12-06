import { useEffect, useRef, useState } from 'react';
import { createChart, ColorType } from 'lightweight-charts';

export default function PriceChart({ chart }) {
  const ref = useRef(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!chart || !ref.current) return;

    if (!ready) {
      const api = createChart(ref.current, {
        layout: {
          background: { type: ColorType.Solid, color: '#0e0d0d' },
          textColor: '#ffffff',
          fontSize: 11,
          fontFamily: 'system-ui, -apple-system, sans-serif',
        },
        width: ref.current.clientWidth || 700,
        height: 380,
        rightPriceScale: {
          scaleMargins: { top: 0.2, bottom: 0.25 },
        },
        timeScale: {
          timeVisible: true,
          secondsVisible: false,
        },
        grid: {
          vertLines: { color: '#211818' },
          horzLines: { color: '#211818' },
        },
        handleScroll: true,
        handlePinch: true,
      });

      const candleSeries = api.addCandlestickSeries({
        upColor: '#45e18c',
        downColor: '#ff5147',
        borderVisible: false,
        wickUpColor: '#45e18c',
        wickDownColor: '#ff5147',
      });
      const ema20Series = api.addLineSeries({ color: '#388eff', lineWidth: 1.5, lineStyle: 0 });
      const ema50Series = api.addLineSeries({ color: '#ffd474', lineWidth: 1.5, lineStyle: 0 });
      const dcUpperSeries = api.addLineSeries({
        color: '#b8b2b2',
        lineWidth: 1,
        lineStyle: 2,
      });
      const dcLowerSeries = api.addLineSeries({
        color: '#b8b2b2',
        lineWidth: 1,
        lineStyle: 2,
      });

      ref.current._series = {
        api,
        candleSeries,
        ema20Series,
        ema50Series,
        dcUpperSeries,
        dcLowerSeries,
      };
      setReady(true);
    }

    const { api, candleSeries, ema20Series, ema50Series, dcUpperSeries, dcLowerSeries } =
      ref.current._series;

    candleSeries.setData(
      chart.candles.map((c) => ({
        time: c.time,
        open: c.o,
        high: c.h,
        low: c.l,
        close: c.c,
      })),
    );

    const withValue = (candles, key) =>
      candles
        .map((c) => ({ time: c.time, value: c[key] }))
        .filter((d) => d.value != null);

    ema20Series.setData(withValue(chart.candles, 'ema20'));
    ema50Series.setData(withValue(chart.candles, 'ema50'));
    dcUpperSeries.setData(withValue(chart.candles, 'donchian_upper'));
    dcLowerSeries.setData(withValue(chart.candles, 'donchian_lower'));

    api.timeScale().fitContent();
    api.applyOptions({ width: ref.current.clientWidth || 700 });
  }, [chart, ready]);

  return (
    <div className="price-chart" ref={ref} style={{ width: '100%', height: 380 }}>
      <p className="chart-caption">
        Ceny z Yahoo są orientacyjne względem CFD XTB
      </p>
    </div>
  );
}
