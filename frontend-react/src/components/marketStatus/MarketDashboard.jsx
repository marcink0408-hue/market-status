import { useState } from 'react';
import { usePublication } from '../../hooks/usePublication.js';
import { DATA_SOURCE, RUN_STATUS } from '../../types/contract.js';
import { freshnessPl, runStatusPl, runStatusPl as rsPl } from '../../utils/marketStatusPl.js';
import { formatIsoShort } from '../../utils/format.js';
import InstrumentRow from './InstrumentRow.jsx';

export default function MarketDashboard() {
  const {
    contract, error, fetchError, source, lastGood, isLoading, hasData,
    isLastGoodFallback, refresh,
  } = usePublication();

  const [activeSymbol, setActiveSymbol] = useState(null);

  if (isLoading) {
    return (
      <section className="ms-dashboard ms-loading">
        <h2>Ładowanie danych rynku...</h2>
      </section>
    );
  }

  // Brak danych i brak last_good → błąd pobierania.
  if (!hasData && !contract) {
    return (
      <section className="ms-dashboard ms-error">
        <h2>Brak danych</h2>
        <p>{fetchError || error || 'Nie udało się wczytać danych rynku.'}</p>
        <button type="button" onClick={refresh} className="btn-retry">
          Spróbuj ponownie
        </button>
      </section>
    );
  }

  const instruments = contract ? contract.instruments : [];
  const runInfo = contract
    ? { run_status: contract.run_status, data_status: contract.data_status, run_id: contract.run_id, generated_at: contract.generated_at }
    : null;

  // Ostrzeżenia per instrument (świeżość, błąd).
  const instrumentWarnings = new Map();
  for (const inst of instruments) {
    const w = [];
    if (inst.status === 'DATA_ERROR') w.push(inst.error || 'Brak danych');
    if (!inst.data_reliable) w.push('Dane niewiarygodne');
    const worst = Object.values(inst.data_freshness || {}).find(
      (f) => f === 'STALE' || f === 'UNRELIABLE'
    );
    if (worst) w.push(`Dane: ${freshnessPl(worst).label}`);
    if (w.length > 0) instrumentWarnings.set(inst.symbol, w.join(' · '));
  }

  return (
    <section className="ms-dashboard">
      {/* Nagłówek + status przebiegu + świeżość */}
      <div className="ms-header">
        <h1 className="ms-title">Panel sytuacji rynkowej</h1>
        <div className="ms-run-status">
          {runInfo && (
            <>
              <span className={`badge rs-${runInfo.run_status && runInfo.run_status.toLowerCase()}`}>
                {runStatusPl(runInfo.run_status).label}
              </span>
              <span className="badge ds">
                {runInfo.data_status ? freshnessPl(runInfo.data_status).label : '—'}
              </span>
              <span className="meta">Run: {runInfo.run_id || '—'}</span>
              <span className="meta">{runInfo.generated_at ? formatIsoShort(runInfo.generated_at) : '—'}</span>
            </>
          )}
        </div>
      </div>

      {/* Komunikat o fallbacku na ostatni poprawny stan */}
      {isLastGoodFallback && lastGood && (
        <div className="ms-alert ms-alert-lastgood">
          <strong>Uwaga: prezentowany jest ostatni poprawny stan, a nie najnowsza analiza.</strong>
          {` (ostatnia analiza: ${formatIsoShort(lastGood.last_good_analysis_at || lastGood.generated_at)})`}
        </div>
      )}

      {/* Ostrzeżenia globalne z kontraktu */}
      {contract && contract.warnings && contract.warnings.length > 0 && (
        <div className="ms-alert ms-alert-warning">
          {contract.warnings.map((w, i) => (
            <div key={i} className="warn-line">⚠ {w}</div>
          ))}
        </div>
      )}

      {/* Błąd kontraktu (np. nieznana wersja schematu) — ale dane z last_good są pokazywane */}
      {error && !fetchError && (
        <div className="ms-alert ms-alert-contract">
          ⚠ {error}
        </div>
      )}

      {/* Błąd pobierania sieci (dane mogą być z last_good) */}
      {fetchError && (
        <div className="ms-alert ms-alert-fetch">
          ⚠ Nie udało się pobrać najnowszych danych: {fetchError}. {isLastGoodFallback ? 'Pokażono ostatni poprawny stan.' : ''}
        </div>
      )}

      <div className="ms-toolbar">
        <button type="button" onClick={refresh} className="btn-refresh">
          ↻ Odśwież
        </button>
        <span className="source-tag" title={source}>
          Źródło: {source === DATA_SOURCE.CURRENT ? 'aktualne' : source === DATA_SOURCE.LAST_GOOD ? 'ostatni poprawny stan' : 'brak'}
        </span>
      </div>

      <div className="ms-grid-label">Instrumenty ({instruments.length})</div>
      <div className="ms-grid" role="grid" aria-label="Sytuacja rynkowa per instrument">
        {instruments.map((inst) => {
          const instWithWarning = { ...inst, warning: instrumentWarnings.get(inst.symbol) };
          const selected = String(activeSymbol).toLowerCase() === String(inst.symbol).toLowerCase();
          return (
            <InstrumentRow
              key={inst.symbol}
              instrument={{ ...instWithWarning, selected }}
              onSelect={(i) => setActiveSymbol(i.symbol)}
            />
          );
        })}
        {instruments.length === 0 && (
          <div className="ms-empty">Brak instrumentów w rejestrze backendu.</div>
        )}
      </div>

      <div className="ms-footer-note">
        Źródło prawdy: backend (PublicationContract). Frontend tylko wyświetla dane — nie oblicza sygnałów.
      </div>
    </section>
  );
}
