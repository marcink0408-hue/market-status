import { useEffect, useState } from 'react';
import { formatIsoShort } from '../../utils/format.js';
import { useResearchSummary } from '../../hooks/useResearchSummary.js';
import { EVIDENCE_CLASS, EVIDENCE_LABELS, RESEARCH_ERROR } from '../../types/researchSummary.js';

export default function ResearchPanel({ contract, onBack }) {
  const backendResearch = (contract && contract.research) || (contract && contract.diagnostics && contract.diagnostics.research) || null;
  const { summary, error, errorCode, loading, available, refresh } = useResearchSummary();

  useEffect(() => {
    if (backendResearch && !available) {
      // brak osobnego raportu to nie brak wyników — badanie nie wykonane
    }
  }, [backendResearch, available]);

  if (loading) {
    return (
      <section className="ms-research">
        <div className="ms-sub-header">
          <button type="button" onClick={onBack} className="btn-back">← Wróć</button>
          <h2>Research i jakość strategii</h2>
        </div>
        <p className="muted">Ładowanie podsumowania RESEARCH...</p>
      </section>
    );
  }

  return (
    <section className="ms-research">
      <div className="ms-sub-header">
        <button type="button" onClick={onBack} className="btn-back">← Wróć</button>
        <h2>Research i jakość strategii</h2>
      </div>
      <p className="muted">
        Informacje z modułu RESEARCH. Frontend nie wylicza własnych metryk — wszystkie wyniki pochodzą z backendu.
      </p>

      {error && (
        <div className="research-alert research-alert-error">
          <strong>⚠ {error}</strong>
          {errorCode === RESEARCH_ERROR.FILE_NOT_FOUND && (
            <p className="muted">Uruchom badanie RESEARCH w cyklu analitycznym, aby pojawił się raport podsumowujący.</p>
          )}
          {errorCode === RESEARCH_ERROR.UNKNOWN_SCHEMA_VERSION && (
            <p className="muted">Niezgodna wersja schematu — zgłoś do zespołu analitycznego.</p>
          )}
          {errorCode === RESEARCH_ERROR.STALE_REPORT && (
            <p className="muted">Raport jest nieaktualny — wymaga ponownego wygenerowania.</p>
          )}
          <button type="button" onClick={refresh} className="btn-retry">Odśwież</button>
        </div>
      )}

      {available && summary && (
        <div className="research-summary-card">
          <h3>Podsumowanie badania RESEARCH</h3>
          <div className="research-meta">
            <span><strong>Raport:</strong> {summary.report_id}</span>
            <span><strong>Przebieg:</strong> {summary.run_id}</span>
            <span><strong>Wygenerowano:</strong> {summary.generated_at ? formatIsoShort(summary.generated_at) : '—'}</span>
            <span><strong>Silnik:</strong> {summary.engine_version}</span>
          </div>
          <div className="research-class">
            <span className={`ev-badge ${EVIDENCE_LABELS[summary.evidence_quality]?.class || ''}`}>
              {EVIDENCE_LABELS[summary.evidence_quality]?.label || summary.evidence_quality}
            </span>
            <p className="muted">{summary.status}</p>
          </div>
          <table className="research-table">
            <thead>
              <tr>
                <th>Strategia</th><th>Okres</th><th>Transakcje</th><th>Oczekiwanie (R)</th><th>Zysk netto (R)</th><th>Walk-forward</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>{(summary.strategy_ids || []).join(', ') || '—'}</td>
                <td>{summary.period?.data_start && summary.period?.data_end
                  ? `${formatIsoShort(summary.period.data_start)} – ${formatIsoShort(summary.period.data_end)}`
                  : '—'}</td>
                <td>{summary.sample_size?.n_trades ?? '—'}</td>
                <td>{summary.metrics?.expectancy_r != null ? summary.metrics.expectancy_r : '—'}</td>
                <td>{summary.metrics?.net_profit_r != null ? summary.metrics.net_profit_r : '—'}</td>
                <td>{summary.walk_forward ? 'Tak' : 'Nie'}</td>
              </tr>
            </tbody>
          </table>
          {summary.train_validation_holdout && Object.keys(summary.train_validation_holdout).length > 0 && (
            <div className="research-section">
              <h4>Podział danych</h4>
              <table className="research-table">
                <tbody>
                  {Object.entries(summary.train_validation_holdout).map(([key, val]) => (
                    <tr key={key}><td>{key}</td><td>{val}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {summary.data_limitations && summary.data_limitations.length > 0 && (
            <div className="research-section">
              <h4>Ograniczenia danych</h4>
              <ul className="research-list">{summary.data_limitations.map((t, i) => <li key={i}>{t}</li>)}</ul>
            </div>
          )}
          {summary.methodological_warnings && summary.methodological_warnings.length > 0 && (
            <div className="research-section">
              <h4>Ostrzeżenia metodologiczne</h4>
              <ul className="research-list">{summary.methodological_warnings.map((t, i) => <li key={i}>{t}</li>)}</ul>
              <p className="muted">
                Klasa jakości dowodów ({summary.evidence_quality}) jest ustalana przez backend. Frontend nie może jej zmienić ani przyznać ROBUST bez spełnienia warunków metodologicznych.
              </p>
            </div>
          )}
        </div>
      )}

      {!available && !error && (
        <div className="research-empty">
          <p>Brak raportu podsumowującego RESEARCH.</p>
          <p className="muted">
            {backendResearch
              ? 'W kontrakcie publikacji znajdują się informacje research, ale osobny raport (research_summary.json) nie został jeszcze wygenerowany.'
              : 'Moduł RESEARCH nie dostarczył jeszcze wyników do tego przebiegu.'}
          </p>
          <p className="muted">Brak raportu nie jest traktowany jako strategia odrzucona ani jako brak wyników badań — po prostu badanie nie zostało jeszcze wykonane.</p>
        </div>
      )}
    </section>
  );
}
