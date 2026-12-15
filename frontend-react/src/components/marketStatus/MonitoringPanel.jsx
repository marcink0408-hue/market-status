import { formatIsoShort } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';
import {
  freshnessPl, runStatusPl, formatRunId,
} from '../../utils/marketStatusPl.js';

/* Renderuje wartość diagnostyczną — obiekty jako czytelny tekst, primitives jak dotąd. */
function renderDiagnosticValue(v) {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'object') {
    try {
      return JSON.stringify(v, null, 2);
    } catch {
      return String(v);
    }
  }
  return String(v);
}

export default function MonitoringPanel({ contract, onBack }) {
  const dataStatus = (contract && contract.data_status) || '—';
  const runStatus = (contract && contract.run_status) || '—';
  const runId = (contract && contract.run_id) || '—';
  const generatedAt = (contract && contract.generated_at) || null;
  const lastGoodAt = (contract && contract.last_good_analysis_at) || null;
  const warnings = (contract && contract.warnings) || [];
  const diagnostics = (contract && contract.diagnostics) || {};
  const df = (contract && contract.data_freshness) || {};

  const runLab = runStatusPl(runStatus);
  const dataLab = freshnessPl(dataStatus);

  // Licznik instrumentów z danymi niewiarygodnymi (osobno od data_error_instruments)
  const unreliableCount = diagnostics.unreliable_instruments != null
    ? diagnostics.unreliable_instruments
    : (contract && contract.instruments
        ? contract.instruments.filter((i) => i.data_reliable === false).length
        : 0);

  return (
    <section className="ms-monitoring">
      <div className="ms-sub-header">
        <button type="button" onClick={onBack} className="btn-back">← Wróć</button>
        <h2>Monitoring i wiarygodność danych</h2>
      </div>
      <p className="muted">
        Statusy pochodzą z kontraktu publikacji i diagnostyki OPS. Zielony kolor nie oznacza, że plik JSON się udało pobrać —
        oznacza, że dane są aktualne i wiarygodne.
      </p>
      <div className="ms-mon-cards">
        <div className="mon-card">
          <div className="mon-label">Przebieg silnika</div>
          <div className={`mon-value ${runLab.class.toLowerCase().replace('rs-','rs-')}`}>{runLab.label}</div>
          <div className="mon-sub">run_id: {formatRunId(runId)}</div>
        </div>
        <div className="mon-card">
          <div className="mon-label">Świeżość danych</div>
          <div className={`mon-value ${dataLab.class.toLowerCase().replace('fs-','fs-')}`}>{dataLab.label}</div>
          <div className="mon-sub">{generatedAt ? formatIsoShort(generatedAt) : '—'}</div>
        </div>
        <div className="mon-card">
          <div className="mon-label">Ostatnia poprawna analiza</div>
          <div className="mon-value">{lastGoodAt ? formatIsoShort(lastGoodAt) : '—'}</div>
          <div className="mon-sub">last_good_analysis_at</div>
        </div>
        <div className="mon-card">
          <div className="mon-label">Ostrzeżenia</div>
          <div className="mon-value warn">{warnings.length}</div>
          <div className="mon-sub">z kontraktu publikacji</div>
        </div>
      </div>

      {warnings.length > 0 && (
        <div className="mon-warnings">
          <h3>Ostrzeżenia</h3>
          <ul>
            {warnings.map((w, i) => <li key={i}>⚠ {w}</li>)}
          </ul>
        </div>
      )}

      <div className="mon-diag">
        <h3>Diagnostyka operacyjna</h3>
        <div className="diag-grid">
          {Object.entries(diagnostics).map(([k, v]) => (
            <div key={k} className="diag-item">
              <span className="diag-key">{k}</span>
              <span className="diag-val">{renderDiagnosticValue(v)}</span>
            </div>
          ))}
          {Object.keys(diagnostics).length === 0 && <span className="muted">Brak dodatkowej diagnostyki.</span>}
        </div>
      </div>

      {unreliableCount > 0 && (
        <div className="mon-warnings mon-warnings-unreliable">
          <h3>⚠ Dane niewiarygodne</h3>
          <p>
            {unreliableCount} instrument(ów) ma dane oznaczone jako niewiarygodne (UNRELIABLE).
            Sygnały dla tych instrumentów nie są publikowane jako READY.
          </p>
        </div>
      )}

      <div className="mon-fresh-table">
        <h3>Świeżość danych per instrument i interwał</h3>
        <table>
          <thead>
            <tr><th>Instrument</th><th>Interwał</th><th>Poziom</th><th>Wiek</th></tr>
          </thead>
          <tbody>

            {contract && contract.instruments ? (
              contract.instruments.flatMap((inst) => {
                const dfs = inst.data_freshness || {};
                const tfs = Object.keys(dfs);
                if (tfs.length === 0) {
                  return (
                    <tr key={inst.symbol}>
                      <td>{formatSymbolName(inst.symbol)}</td>
                      <td colspan="3">—</td>
                    </tr>
                  );
                }
                return tfs.map((tf) => (
                  <tr key={inst.symbol + '-' + tf}>
                    <td>{formatSymbolName(inst.symbol)}</td>
                    <td>{tf}</td>
                    <td><span className={`fs-${dfs[tf] && dfs[tf].toLowerCase()}`}>{dfs[tf]}</span></td>
                    <td>{inst.data_age_days != null ? inst.data_age_days.toFixed(1) + ' dn.' : '—'}</td>
                  </tr>
                ));
              })
            ) : null}
          </tbody>
        </table>
      </div>

    </section>
  );
}
