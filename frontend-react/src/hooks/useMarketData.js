import { useState, useEffect, useCallback, useRef } from 'react';
import { MAX_DATA_AGE_DAYS, dataDir } from '../config.js';
import { isRecentBar } from '../utils/format.js';

export function isDemo() {
  if (typeof globalThis === 'undefined' || !globalThis.window) return false;
  return /(?:^|[?&])demo=1(?:&|$)/.test(globalThis.window.location.search);
}

function baseUrl() {
  const base = import.meta.env.BASE_URL || '/';
  return base.endsWith('/') ? base : base + '/';
}

function url(path) {
  return baseUrl() + path + '?v=' + Date.now();
}

export function useMarketData() {
  const demo = isDemo();
  const [state, setState] = useState(null);
  const [charts, setCharts] = useState({});
  const [history, setHistory] = useState(null);
  const [status, setStatus] = useState('loading'); // loading | ready | error
  const [error, setError] = useState(null);
  const [dataAgeWarning, setDataAgeWarning] = useState(false);
  const requestIdRef = useRef(0);

  const loadState = useCallback(async () => {
    const requestId = ++requestIdRef.current;
    setStatus('loading');
    setError(null);

    try {
      const statePath = demo ? 'demo/state.json' : `${dataDir()}/state.json`;
      const res = await fetch(url(statePath), { cache: 'no-store' });
      if (!res.ok) throw new Error(`HTTP ${res.status} dla ${statePath}`);
      const data = await res.json();
      if (requestId !== requestIdRef.current) return;
      setState(data);
      setDataAgeWarning(isRecentBar(data.last_bar_date, MAX_DATA_AGE_DAYS));

      const histPath = demo ? 'demo/history/signals.json' : `${dataDir()}/history/signals.json`;
      try {
        const hres = await fetch(url(histPath), { cache: 'no-store' });
        if (hres.ok) {
          const hist = await hres.json();
          setHistory(hist);
        }
      } catch (e) {
        // Historia nie jest krytyczna dla widoku głównego.
        setHistory(null);
      }

      setStatus('ready');
    } catch (err) {
      if (requestId !== requestIdRef.current) return;
      setStatus('error');
      setError(err.message || 'Nie udało się wczytać danych rynku.');
      setDataAgeWarning(false);
    }
  }, [demo]);

  const [chartLoading, setChartLoading] = useState({});
  const [chartError, setChartError] = useState({});

  const loadChart = useCallback(
    async (symbol) => {
      if (!symbol) return { data: null, error: 'Brak symbolu instrumentu' };
      if (charts[symbol]) return { data: charts[symbol], error: null };
      setChartLoading((prev) => ({ ...prev, [symbol]: true }));
      setChartError((prev) => ({ ...prev, [symbol]: null }));
      try {
        const chartPath = demo ? `demo/chart/${symbol}.json` : `${dataDir()}/chart/${symbol}.json`;
        const res = await fetch(url(chartPath), { cache: 'no-store' });
        if (!res.ok) {
          const err = `HTTP ${res.status}`;
          setChartError((prev) => ({ ...prev, [symbol]: err }));
          setChartLoading((prev) => ({ ...prev, [symbol]: false }));
          return { data: null, error: err };
        }
        const json = await res.json();
        setCharts((prev) => ({ ...prev, [symbol]: json }));
        setChartLoading((prev) => ({ ...prev, [symbol]: false }));
        return { data: json, error: null };
      } catch (e) {
        const err = e instanceof Error ? e.message : 'Błąd pobierania wykresu';
        setChartError((prev) => ({ ...prev, [symbol]: err }));
        setChartLoading((prev) => ({ ...prev, [symbol]: false }));
        return { data: null, error: err };
      }
    },
    [demo, charts],
  );

  useEffect(() => {
    loadState();
    return () => {
      requestIdRef.current += 1;
    };
  }, [loadState]);

  const instruments = state ? state.instruments : [];
  const readyInstruments = instruments.filter((i) => i.status === 'READY');
  const lastBarDate = state ? state.last_bar_date : null;
  const fxRates = state ? state.fx_rates : {};

  return {
    demo,
    state,
    instruments,
    readyInstruments,
    charts,
    chartLoading,
    chartError,
    history,
    status,
    error,
    dataAgeWarning,
    lastBarDate,
    fxRates,
    loadChart,
    refresh: loadState,
  };
}
