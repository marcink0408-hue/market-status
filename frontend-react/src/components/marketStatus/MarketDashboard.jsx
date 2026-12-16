import { useState } from 'react';
import { usePublication } from '../../hooks/usePublication.js';
import { freshnessPl } from '../../utils/marketStatusPl.js';
import { formatIsoShort } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';

const STAGE_LABELS = {
  0: { id: 0, name: 'BRAK SETUPU', color: '#ef4444' },
  1: { id: 1, name: 'RADAR / IMPULS', color: '#f59e0b' },
  2: { id: 2, name: 'POTWIERDZENIE', color: '#f59e0b' },
  3: { id: 3, name: 'PEŁNE WYRÓWNANIE', color: '#22c55e' },
};

function stageInfo(stage) {
  return STAGE_LABELS[stage] || STAGE_LABELS[0];
}

// Lampki warunków: zielone = spełniony, czerwony = niespełniony,
// żółty tylko tam, gdzie wynika to z logiki etapu/statusu (brak danych).
function lamps(flags, insufficient) {
  if (!Array.isArray(flags) || flags.length === 0) {
    return [null, null, null].map(() => ({ color: '#6b6b6b', title: '—' }));
  }
  if (insufficient) {
    return [null, null, null].map(() => ({ color: '#ffd474', title: 'Brak danych — nie wyliczono' }));
  }
  return flags.map((f) => ({
    color: f === true ? '#45e18c' : '#ff5147',
    title: f === true ? 'Spełniony' : 'Niespełniony',
  }));
}

export default function MarketDashboard({ onSelect }) {
  const {
    contract, error, fetchError, lastGood, isLoading, hasData,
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

      <div className="ms-grid-label">Instrumenty ({instruments.length})</div>
      <div className="ms-row" role="grid" aria-label="Sytuacja rynkowa per instrument">
        {instruments.map((inst) => {
          const warning = instrumentWarnings.get(inst.symbol);
          const longStage = inst.long_stage != null ? inst.long_stage : 0;
          const shortStage = inst.short_stage != null ? inst.short_stage : 0;
          const longLI = stageInfo(longStage);
          const shortLI = stageInfo(shortStage);
          const longLamps = lamps(inst.checklist_long, inst.long_insufficient_data);
          const shortLamps = lamps(inst.checklist_short, inst.short_insufficient_data);

          return (
            <button
              key={inst.symbol}
              type="button"
              className="ms-inst-card"
              onClick={() => onSelect?.(inst.symbol)}
              title={warning ? `${formatSymbolName(inst.symbol)}: ${warning}` : undefined}
            >
              <div className="ms-inst-symbol">{formatSymbolName(inst.symbol)}</div>
              <div className="ms-inst-body">
                <div className="ms-inst-direction">
                  <span className="ms-inst-dir-tag">LONG</span>
                  <div className="ms-inst-lamps">
                    {longLamps.map((l, i) => (
                      <span key={i} className="ms-inst-lamp" style={{ background: l.color }} title={l.title} />
                    ))}
                  </div>
                  <span className="ms-inst-stage" style={{ color: longLI.color }}>
                    {longLI.name} — {longStage}/3
                  </span>
                </div>
                <div className="ms-inst-direction">
                  <span className="ms-inst-dir-tag">SHORT</span>
                  <div className="ms-inst-lamps">
                    {shortLamps.map((l, i) => (
                      <span key={i} className="ms-inst-lamp" style={{ background: l.color }} title={l.title} />
                    ))}
                  </div>
                  <span className="ms-inst-stage" style={{ color: shortLI.color }}>
                    {shortLI.name} — {shortStage}/3
                  </span>
                </div>
              </div>
              {warning && (
                <span className="ms-inst-warn" title={warning}>⚠</span>
              )}
            </button>
          );
        })}
        {instruments.length === 0 && (
          <div className="ms-empty">Brak instrumentów w rejestrze backendu.</div>
        )}
      </div>
    </section>
  );
}