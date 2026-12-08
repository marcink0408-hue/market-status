import { useState, useEffect, useCallback } from 'react';
import { createAdapter } from '../adapters/publicationAdapter.js';
import { DATA_SOURCE } from '../types/contract.js';

export function usePublication() {
  const [state, setState] = useState({
    contract: null,
    error: null,
    fetchError: null,
    source: DATA_SOURCE.NONE,
    lastGood: null,
    isLoading: true,
    hasData: false,
    isLastGoodFallback: false,
  });

  const load = useCallback(async () => {
    setState((prev) => ({ ...prev, isLoading: true }));
    try {
      const adapter = createAdapter();
      const fs = await adapter.load();
      setState({
        contract: fs.contract,
        error: fs.error,
        fetchError: fs.fetchError,
        source: fs.source,
        lastGood: fs.lastGood,
        isLoading: false,
        hasData: fs.hasData,
        isLastGoodFallback: fs.isLastGoodFallback,
      });
    } catch (err) {
      setState({
        contract: null,
        error: err instanceof Error ? err.message : 'Błąd ładowania danych',
        fetchError: err instanceof Error ? err.message : 'Błąd ładowania danych',
        source: DATA_SOURCE.NONE,
        lastGood: null,
        isLoading: false,
        hasData: false,
        isLastGoodFallback: false,
      });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return { ...state, refresh: load };
}
