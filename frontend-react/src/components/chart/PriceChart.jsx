import { useRef, useState, useEffect, useCallback, useMemo } from 'react';
import { createChart, LineStyle } from 'lightweight-charts';
import { formatPrice } from '../../utils/format.js';
import { LIFECYCLE, TERMINAL_STATUSES } from '../../types/contract.js';

const UP_COLOR = '#45e18c';
const DOWN_COLOR = '#ff5147';
const ENTRY_COLOR = '#bb86fc';
const SL_COLOR = '#ff5147';
const TP_COLOR = '#45e18c';

const NAMES = {
  US500: 'US500',
  UK100: 'UK100',
  EURUSD: 'EUR/USD',
  USDJPY: 'USD/JPY',
  GOLD: 'GOLD',
};

const LEVEL_LABELS_PL = {
  entry: 'Wejście',
  stop: 'Stop Loss',
  target: 'Take Profit',
};

const LIFECYCLE_LABELS = {
  [LIFECYCLE.CANDIDATE]: 'KANDYDAT',
  [LIFECYCLE.ACTIVE]: 'AKTYWNY',
  [LIFECYCLE.ENTRY_REACHED]: 'WEJŚCIE OSIĄGNIĘTE',
  [LIFECYCLE.TARGET_REACHED]: 'CEL OSIĄGNIĘTY',
  [LIFECYCLE.STOP_LOSS_REACHED]: 'STOP LOSS',
  [LIFECYCLE.INVALIDATED]: 'UNIŻDZALNIONY',
  [LIFECYCLE.EXPIRED]: 'WYGASŁY',
  [LIFECYCLE.CANCELLED]: 'ANULOWANY',
  [LIFECYCLE.CLOSED]: 'ZAMKNIĘTY',
};

function fmtPrice(symbol, v) {
  if (v == null) return '—';
  return formatPrice(symbol, v);
}

function formatSymbolNameFromXtb(xtb) {
  return NAMES[xtb] || xtb;
}

// Czy poziomy sygnału powinny być pokazywane jako aktywne.
// Nie pokazujemy poziomów nieaktualnego (zakończonego) sygnału jako aktywnych.
function isSignalActive(signal) {
  if (!signal) return false;
  const status = signal.lifecycle_status || signal.status || LIFECYCLE.CANDIDATE;
  if (TERMINAL_STATUSES.has(status)) return false;
  const engineStatus = signal.status;
  if (
    engineStatus === 'TP' ||
    engineStatus === 'SL' ||
    engineStatus === 'EXPIRED' ||
    engineStatus === 'INVALIDATED' ||
    engineStatus === 'CLOSED'
  ) {
    return false;
  }
  return true;
}

export default function PriceChart({ chart, signal, loading, error, symbol, timeframe = 'D1' }) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const seriesRef = useRef(null);
  const volumeRef = useRef(null);
  const priceLinesRef = useRef(null);
  const [size, setSize] = useState({ w: 0, h: 0 });

  const candles = (chart && chart.candles) || [];
  const n = candles.length;
  const decimals = chart ? chart.decimals : 2;
  const lastClose = chart ? chart.last_close : null;
  const available = Boolean(chart && chart.candles && chart.candles.length > 0);

  const seriesData = useMemo(() => {
    if (!available) return [];
    return candles.map((c) => ({
      time: c.time,
      open: c.o,
      high: c.h,
      low: c.l,
      close: c.c,
    }));
  }, [available, candles]);

  const volumeData = useMemo(() => {
    if (!available) return [];
    return candles
      .filter((c) => c.volume != null)
      .map((c) => ({
        time: c.time,
        value: c.volume,
        color: c.c >= c.o ? UP_COLOR : DOWN_COLOR,
      }));
  }, [available, candles]);

  const active = isSignalActive(signal);

  const measure = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const w = el.clientWidth || 0;
    const h = el.clientHeight || 0;
    if (w > 0 && h > 0 && (w !== size.w || h !== size.h)) {
      setSize({ w, h });
    }
  }, [size.w, size.h]);

  useEffect(() => {
    measure();
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  }, [measure]);

  // Inicjalizacja wykresu lightweight-charts (raz przy montowaniu).
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const { w, h } = size;
    const width = w > 0 ? w : 700;
    const height = h > 0 ? h : 360;

    const chartInstance = createChart(el, {
      width,
      height,
      layout: {
        background: { type: 'solid', color: '#0e0d0d' },
        textColor: '#e5e7eb',
        fontSize: 12,
        fontFamily: 'system-ui, sans-serif',
      },
      rightPriceScale: { scaleMargins: { top: 0.15, bottom: 0.15 }, borderVisible: false },
      leftPriceScale: { scaleMargins: { top: 0.15, bottom: 0.25 }, borderVisible: false },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderVisible: false,
        fixLeftEdge: false,
        fixRightEdge: false,
      },
      crosshair: {
        mode: 1,
        vertLine: { color: '#71717a', width: 1, style: LineStyle.Dashed },
        horzLine: { color: '#71717a', width: 1, style: LineStyle.Dashed },
      },
      handleScroll: true,
      handlePinch: true,
    });

    const candleSeries = chartInstance.addCandlestickSeries({
      upColor: UP_COLOR,
      downColor: DOWN_COLOR,
      borderVisible: false,
      wickUpColor: UP_COLOR,
      wickDownColor: DOWN_COLOR,
    });
    seriesRef.current = candleSeries;

    const volumeSeries = chartInstance.addHistogramSeries({
      title: 'Wolumen',
      priceFormat: { type: 'volume' },
      scaleMargins: { top: 0.7, bottom: 0 },
    });
    volumeRef.current = volumeSeries;
    priceLinesRef.current = [];

    if (seriesData.length > 0) {
      candleSeries.setData(seriesData);
      chartInstance.timeScale().fitContent();
    }
    if (volumeData.length > 0) {
      volumeSeries.setData(volumeData);
    }

    chartRef.current = chartInstance;

    return () => {
      // Usuń linie poziome przed zniszczeniem instancji wykresu.
      const series = seriesRef.current;
      if (series) {
        for (const line of priceLinesRef.current || []) {
          try {
            series.removePriceLine(line);
          } catch (e) {
            // ignoruj
          }
        }
        priceLinesRef.current = null;
      }
      chartInstance.remove();
      chartRef.current = null;
      seriesRef.current = null;
      volumeRef.current = null;
    };
  }, []); // inicjalizacja raz

  // Aktualizacja wymiarów (responsywność).
  useEffect(() => {
    const chartInstance = chartRef.current;
    if (!chartInstance) return;
    const { w, h } = size;
    if (w > 0 && h > 0) {
      chartInstance.applyOptions({ width: w, height: h });
    }
  }, [size.w, size.h]);

  // Aktualizacja danych przy zmianie chart / interwału.
  // chartRef.current to jedyna autoryzowana referencja do instancji wykresu
  // (lightweight-charts v4 nie udostępnia series.chart()).
  useEffect(() => {
    const series = seriesRef.current;
    const chartInstance = chartRef.current;
    const volume = volumeRef.current;
    if (!series || !chartInstance) return;
    series.setData(seriesData);
    if (volume) volume.setData(volumeData);
    if (seriesData.length > 0) {
      chartInstance.timeScale().fitContent();
    }
  }, [seriesData, volumeData, timeframe]);

  // Poziomy Entry / SL / TP z sygnału (backend), tylko gdy sygnał aktywny.
  // Linie są tworzone raz i zastępowane przy zmianie sygnału — nie duplikują się
  // przy wielokrotnym wywołaniu efektu React dla tego samego wykresu.
  useEffect(() => {
    const series = seriesRef.current;
    if (!series) return;

    // Usuń poprzednie linie poziome (uniknięcie duplikacji instancji poziomów).
    const previous = priceLinesRef.current || [];
    for (const line of previous) {
      try {
        series.removePriceLine(line);
      } catch (e) {
        // linia już usunięta — ignoruj
      }
    }

    const entry = active && signal.entry != null ? signal.entry : null;
    const sl = active && (signal.stop_loss ?? signal.stop) != null ? (signal.stop_loss ?? signal.stop) : null;
    const tp = active && (signal.tp1 ?? signal.take_profit ?? signal.target) != null ? (signal.tp1 ?? signal.take_profit ?? signal.target) : null;

    const lines = [];
    if (entry != null) {
      lines.push(
        series.createPriceLine({
          price: entry,
          color: ENTRY_COLOR,
          lineWidth: 1.5,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: LEVEL_LABELS_PL.entry,
        })
      );
    }
    if (sl != null) {
      lines.push(
        series.createPriceLine({
          price: sl,
          color: SL_COLOR,
          lineWidth: 1.5,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: LEVEL_LABELS_PL.stop,
        })
      );
    }
    if (tp != null) {
      lines.push(
        series.createPriceLine({
          price: tp,
          color: TP_COLOR,
          lineWidth: 1.5,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: LEVEL_LABELS_PL.target,
        })
      );
    }
    priceLinesRef.current = lines;
  }, [signal, active]);

  // Znacznik zdarzenia sygnału (z historii lifecycle) na ostatniej świecy.
  useEffect(() => {
    const series = seriesRef.current;
    if (!series || !signal || !seriesData.length) return;
    const status = signal.lifecycle_status || signal.status || LIFECYCLE.CANDIDATE;
    const label = LIFECYCLE_LABELS[status] || status;
    const last = seriesData[seriesData.length - 1];
    series.setMarkers([
      {
        time: last.time,
        position: 'below',
        color: TERMINAL_STATUSES.has(status) ? '#9ca3af' : ENTRY_COLOR,
        shape: 'circle',
        text: label,
      },
    ]);
  }, [signal, seriesData]);

  if (!available) {
    const detail = error || 'Brak danych wykresu.';
    return (
      <div
        ref={containerRef}
        className="chart-panel chart-empty"
        style={{
          width: '100%',
          height: size.h > 0 ? size.h : 360,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#9ca3af',
          background: '#0e0d0d',
        }}
      >
        <p>Wykres niedostępny.</p>
        <p className="muted">{detail}</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div
        ref={containerRef}
        className="chart-panel chart-loading"
        style={{
          width: '100%',
          height: size.h > 0 ? size.h : 360,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#9ca3af',
          background: '#0e0d0d',
        }}
      >
        <p>Ładowanie danych wykresu...</p>
      </div>
    );
  }

  const title = signal
    ? `Wykres — ${formatSymbolNameFromXtb(signal.xtb_symbol || signal.symbol || symbol)} (${timeframe})`
    : `Wykres — ${formatSymbolNameFromXtb(symbol)} (${timeframe})`;

  const activeInfo = active ? (
    <span className="badge badge-active">Sygnał aktywny — poziomy z sygnału (Entry / SL / TP)</span>
  ) : (
    <span className="badge badge-inactive">Sygnał nieaktywny / zakończony — poziomy nie są pokazywane</span>
  );

  return (
    <div className="price-chart" style={{ width: '100%', height: size.h > 0 ? size.h : 360, position: 'relative', background: '#0e0d0d' }}>
      <div className="chart-header" style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
        <h3 className="chart-title" style={{ margin: 0, fontSize: 14 }}>{title}</h3>
        <span className="chart-timeframe">{timeframe}</span>
        {activeInfo}
      </div>
      <div ref={containerRef} className="chart-container" style={{ width: '100%', height: size.h > 0 ? size.h : 360 }} />
    </div>
  );
}

