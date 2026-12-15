import { useState } from 'react';
import { usePublication } from '../../hooks/usePublication.js';
import { DATA_SOURCE } from '../../types/contract.js';
import { freshnessPl, runStatusPl } from '../../utils/marketStatusPl.js';
import { formatPrice, formatIsoShort } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';

export default function MarketDashboard({ onSelect }) {
  const {
    contract, error, fetchError, source, lastGood, isLoading, hasData,
    isLastGoodFallback, refresh,
  } = usePublication();

  if (isLoading) {
    return (
      <section className="ms-dashboard ms-loading">
        <h2>Ładowanie danych rynku...</h2>
      </section>
    );
  }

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

      {isLastGoodFallback && lastGood && (
        <div className="ms-alert ms-alert-lastgood">
          <strong>Uwaga: prezentowany jest ostatni poprawny stan, a nie najnowsza analiza.</strong>
          {` (ostatnia analiza: ${formatIsoShort(lastGood.last_good_analysis_at || lastGood.generated_at)})`}
        </div>
      )}

      {contract && contract.warnings && contract.warnings.length > 0 && (
        <div className="ms-alert ms-alert-warning">
          {contract.warnings.map((w, i) => (
            <div key={i} className="warn-line">⚠ {w}</div>
          ))}
        </div>
      )}

      {error && !fetchError && (
        <div className="ms-alert ms-alert-contract">
          ⚠ {error}
        </div>
      )}

      {fetchError && (
        <div className="ms-alert ms-alert-fetch">
          ⚠ Nie udało się pobrać najnowszych danych: {fetchError}. {isLastGoodFallback ? 'Pokażono ostatni poprawny stan.' : ''}
        </div>
      )}

      <div className="ms-toolbar">
        <button type="button" onClick={refresh} className="btn-grafik btn-grafik-glowny">
          ↻ Odśwież
        </button>
        <span className="source-tag" title={source}>
          Źródło: {source === DATA_SOURCE.CURRENT ? 'aktualne' : source === DATA_SOURCE.LAST_GOOD ? 'ostatni poprawny stan' : 'brak'}
        </span>
      </div>

      <div className="ms-grid-label">Instrumenty ({instruments.length})</div>
      <div className="ms-grid" role="grid" aria-label="Sytuacja rynkowa per instrument">
        {instruments.map((inst) => {
          const warning = instrumentWarnings.get(inst.symbol);
          const signal = inst.signal || {};
          const mtf = inst.multi_timeframe || {};
          const strategies = inst.strategies || [];
          const bestSignal = strategies.find((s) => s.is_ready) || strategies.find((s) => s.conformity_pct >= 60) || null;
          const directionLabel = signal.direction || inst.regime || 'NONE';
          const dirClass = directionLabel === 'LONG' ? 'long' : directionLabel === 'SHORT' ? 'short' : 'none';
          const isOpportunity = inst.status === 'READY' && signal.entry != null;

          return (
            <button
              key={inst.symbol}
              type="button"
              className={`instrument-card-grafik ${isOpportunity ? 'selected' : ''}`}
              onClick={() => onSelect?.(inst.symbol)}
            >
              <div className="card-symbol">{formatSymbolName(inst.symbol)}</div>
              <div className="card-name">{inst.group || '—'}</div>
              <div className="card-price">
                {inst.price != null ? formatPrice(inst.symbol, inst.price) : '—'}
              </div>
              <div className={`card-direction ${dirClass}`}>
                {directionLabel === 'LONG' ? 'LONG' : directionLabel === 'SHORT' ? 'SHORT' : '—'}
              </div>
              {isOpportunity && (
                <div className="status-pill-grafik ready">OKAZJA</div>
              )}
              {!isOpportunity && signal.direction && (
                <div className="status-pill-grafik watch">ANALIZA</div>
              )}
              {!signal.direction && (
                <div className="status-pill-grafik none">BRAK SETUPU</div>
              )}
              {warning && (
                <div className="status-pill-grafik error" title={warning}>{warning}</div>
              )}
              <div className="strategy-chip">
                {bestSignal ? (
                  <>
                    <span style={{ fontSize: '0.6rem', color: '#888' }}>STRATEGIA:</span>
                    <span>{bestSignal.strategy_id}</span>
                  </>
                ) : (
                  <span>Brak setupu</span>
                )}
              </div>
            </button>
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