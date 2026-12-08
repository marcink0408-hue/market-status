/* Hook adapterowy dla osobnego kontraktu publikacyjnego RESEARCH.
 *
 * - ładuje podsumowanie RESEARCH z pliku research_summary.json (lokalnie output/,
 *   w produkcji data/ — zgodnie z config.dataDir());
 * - rozpoznaje i sygnalizuje: brak pliku, uszkodzony JSON, nieznaną wersję
 *   schematu, nieaktualny raport, poprawny raport;
 * - nie traktuje braku raportu jako strategii odrzuconej ani braku wyników —
 *   brak raportu to komunikat o braku badania;
 * - nie przelicza metryk — prezentuje wyłącznie to, co dostarczył backend.
 */

import { useState, useEffect, useCallback } from 'react';
import { dataDir } from '../config.js';
import {
  RESEARCH_ERROR,
  RESEARCH_ERROR_MESSAGES,
  RESEARCH_SCHEMA_VERSION,
} from '../types/researchSummary.js';

function baseUrl() {
  const base = typeof import.meta !== 'undefined' && import.meta.env
    ? import.meta.env.BASE_URL || '/'
    : '/';
  return base.endsWith('/') ? base : base + '/';
}

function url(path) {
  return baseUrl() + path + '?v=' + Date.now();
}

export function useResearchSummary({ maxAgeDays } = {}) {
  const [state, setState] = useState({
    summary: null,
    error: null,
    errorCode: null,
    loading: true,
    available: false,
    source: null,
  });

  const load = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, error: null, errorCode: null }));
    const path = `${dataDir()}/research_summary.json`;
    try {
      const res = await fetch(url(path), { cache: 'no-store' });
      if (!res.ok) {
        if (res.status === 404) {
          setState({
            summary: null, error: RESEARCH_ERROR_MESSAGES[RESEARCH_ERROR.FILE_NOT_FOUND],
            errorCode: RESEARCH_ERROR.FILE_NOT_FOUND, loading: false,
            available: false, source: path,
          });
          return;
        }
        throw new Error(`HTTP ${res.status} dla ${path}`);
      }
      const raw = await res.json();

      // Wersja schematu.
      const version = raw && raw.schema_version;
      if (!version) {
        setState({
          summary: null, error: 'Podsumowanie RESEARCH nie zawiera wersji schematu.',
          errorCode: RESEARCH_ERROR.INVALID_SCHEMA, loading: false,
          available: false, source: path,
        });
        return;
      }
      if (version !== RESEARCH_SCHEMA_VERSION) {
        setState({
          summary: null, error: RESEARCH_ERROR_MESSAGES[RESEARCH_ERROR.UNKNOWN_SCHEMA_VERSION](version, RESEARCH_SCHEMA_VERSION),
          errorCode: RESEARCH_ERROR.UNKNOWN_SCHEMA_VERSION, loading: false,
          available: false, source: path,
        });
        return;
      }

      // Nieaktualny raport.
      if (maxAgeDays != null && raw.generated_at) {
        const gen = new Date(raw.generated_at);
        const ageDays = (Date.now() - gen.getTime()) / (1000 * 60 * 60 * 24);
        if (!isNaN(ageDays) && ageDays > maxAgeDays) {
          setState({
            summary: null, error: RESEARCH_ERROR_MESSAGES[RESEARCH_ERROR.STALE_REPORT],
            errorCode: RESEARCH_ERROR.STALE_REPORT, loading: false,
            available: false, source: path,
          });
          return;
        }
      }

      setState({
        summary: raw, error: null, errorCode: null, loading: false,
        available: true, source: path,
      });
    } catch (err) {
      if (err instanceof SyntaxError || (err && err.name === 'SyntaxError')) {
        setState({
          summary: null, error: RESEARCH_ERROR_MESSAGES[RESEARCH_ERROR.INVALID_JSON],
          errorCode: RESEARCH_ERROR.INVALID_JSON, loading: false,
          available: false, source: path,
        });
        return;
      }
      setState({
        summary: null, error: err instanceof Error ? err.message : 'Błąd ładowania podsumowania RESEARCH.',
        errorCode: RESEARCH_ERROR.INVALID_JSON, loading: false,
        available: false, source: path,
      });
    }
  }, [dataDir(), maxAgeDays]);

  useEffect(() => {
    load();
  }, [load]);

  return { ...state, refresh: load };
}
