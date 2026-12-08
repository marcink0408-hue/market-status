/* Hook adapterowy dla danych wykresu (OHLC).
 *
 * Ładuje plik wykresu z ${dataDir()}/chart/<symbol>.json (lokalnie output/,
 * w produkcji data/ — zgodnie z config.dataDir()). Pliki wykresowe są
 * generowane przez backend i nie są redystrybuowane publicznie (output/
 * oraz data_cache/ są wyłączone z wersjonowania).
 *
 * Nie tworzy fikcyjnych świec ani nie interpoluje brakujących danych.
 * Przy braku/uszkodzeniu pliku zwraca available=false i czytelny błąd.
 */

import { useState, useEffect, useCallback } from 'react';
import { dataDir } from '../config.js';

function baseUrl() {
  const base = typeof import.meta !== 'undefined' && import.meta.env
    ? import.meta.env.BASE_URL || '/'
    : '/';
  return base.endsWith('/') ? base : base + '/';
}

function url(path) {
  return baseUrl() + path + '?v=' + Date.now();
}

export function useChartData(symbol) {
  const [state, setState] = useState({
    data: null,
    loading: false,
    error: null,
    available: false,
    source: null,
  });

  const load = useCallback(async () => {
    if (!symbol) {
      setState({ data: null, loading: false, error: 'Brak symbolu instrumentu', available: false, source: null });
      return;
    }
    setState((prev) => ({ ...prev, loading: true, error: null }));
    const path = `${dataDir()}/chart/${String(symbol).toUpperCase()}.json`;
    try {
      const res = await fetch(url(path), { cache: 'no-store' });
      if (!res.ok) {
        if (res.status === 404) {
          setState({
            data: null, loading: false, error: `Brak danych wykresu dla instrumentu: ${symbol}`,
            available: false, source: path,
          });
          return;
        }
        throw new Error(`HTTP ${res.status} dla ${path}`);
      }
      const json = await res.json();
      const available = Boolean(json && json.candles && json.candles.length > 0);
      setState({
        data: available ? json : null,
        loading: false,
        error: available ? null : `Plik wykresu dla ${symbol} nie zawiera świec OHLC`,
        available,
        source: path,
      });
    } catch (e) {
      const err = e instanceof Error ? e.message : 'Błąd pobierania wykresu';
      setState({
        data: null, loading: false, error: err, available: false, source: path,
      });
    }
  }, [symbol, dataDir()]);

  useEffect(() => {
    load();
  }, [load]);

  return { ...state, refresh: load };
}
