import React from 'react';
import { usePublication } from '../../hooks/usePublication.js';
import { freshnessPl } from '../../utils/marketStatusPl.js';
import { formatIsoShort } from '../../utils/format.js';
import { formatSymbolName, XTB_SYMBOLS, DEFAULT_INSTRUMENT, INSTRUMENT_ORDER } from '../../config.js';

const STAGE_LABELS = {
  0: { id: 0, name: 'BRAK SETUPU', color: '#ef4444' },
  1: { id: 1, name: 'RADAR / IMPULS', color: '#f59e0b' },
  2: { id: 2, name: 'POTWIERDZENIE', color: '#f59e0b' },
  3: { id: 3, name: 'PEŁNE WYRÓWNANIE', color: '#22c55e' },
};

function stageInfo(stage) {
  return STAGE_LABELS[stage] || STAGE_LABELS[0];
}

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

function freshnessBadge(level) {
  const map = {
    CURRENT: { label: 'Aktualne', color: '#45e18c' },
    DELAYED_OK: { label: 'Opóźnione', color: '#f59e0b' },
    STALE: { label: 'Nieaktualne', color: '#ff5147' },
    INCOMPLETE: { label: 'Niekompletne', color: '#ffd474' },
    UNRELIABLE: { label: 'Niewiarygodne', color: '#ff5147' },
    UNKNOWN: { label: 'Brak danych', color: '#6b6b6b' },
  };
  return map[level] || map.UNKNOWN;
}

export default function MarketDashboard({ contract }) {
  const {
    error, fetchError, lastGood, isLoading, hasData,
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

  const ordered = [...instruments].sort((a, b) => {
    const aIdx = INSTRUMENT_ORDER.indexOf(String(a.symbol));
    const bIdx = INSTRUMENT_ORDER.indexOf(String(b.symbol));
    const aPos = aIdx === -1 ? Infinity : aIdx;
    const bPos = bIdx === -1 ? Infinity : bIdx;
    if (aPos !== bPos) return aPos - bPos;
    return String(a.symbol).localeCompare(String(b.symbol));
  });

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

      <div className="ms-grid-label">Instrumenty ({instruments.length}) — sygnały LONG / SHORT</div>

      <div className="ms-table-wrap" role="grid" aria-label="Tablica sygnałów wszystkich instrumentów">
        <table className="ms-table" aria-label="Tablica sygnałów">
          <thead>
            <tr>
              <th scope="col">Instrument</th>
              <th scope="col">Symbol XTB</th>
              <th scope="col">Cena</th>
              <th scope="col">Ostatnia świeca D1</th>
              <th scope="col">Status danych</th>
              <th scope="col">LONG</th>
              <th scope="col">Warunki LONG</th>
              <th scope="col">Następny warunek LONG</th>
              <th scope="col">SHORT</th>
              <th scope="col">Warunki SHORT</th>
              <th scope="col">Następny warunek SHORT</th>
            </tr>
          </thead>
          <tbody>
            {ordered.map((inst) => {
              const warning = instrumentWarnings.get(inst.symbol);
              const isDefault = inst.symbol === DEFAULT_INSTRUMENT;
              const longStage = inst.long_stage != null ? inst.long_stage : 0;
              const shortStage = inst.short_stage != null ? inst.short_stage : 0;
              const longLI = stageInfo(longStage);
              const shortLI = stageInfo(shortStage);
              const longLamps = lamps(inst.checklist_long, inst.long_insufficient_data);
              const shortLamps = lamps(inst.checklist_short, inst.short_insufficient_data);
              const fresh = inst.data_freshness || {};
              const d1Level = fresh.D1 || 'UNKNOWN';
              const freshBadge = freshnessBadge(d1Level);
              const price = inst.price != null ? inst.price.toFixed(inst.decimals != null ? inst.decimals : 2) : '—';
              const lastBar = inst.last_bar_time ? formatIsoShort(inst.last_bar_time) : '—';

              return (
                <tr
                  key={inst.symbol}
                  className={`ms-table-row ${isDefault ? 'ms-table-row-default' : ''}`}
                  role="row"
                  title={warning ? `${formatSymbolName(inst.symbol)}: ${warning}` : undefined}
                >
                  <td className="ms-cell ms-cell-name">
                    <div className="inst-name">{formatSymbolName(inst.symbol)}</div>
                  </td>
                  <td className="ms-cell ms-cell-xtb">{XTB_SYMBOLS[inst.symbol] || inst.xtb_symbol || inst.symbol}</td>
                  <td className="ms-cell ms-cell-price">{price}</td>
                  <td className="ms-cell ms-cell-date">{lastBar}</td>
                  <td className="ms-cell ms-cell-status">
                    <span className={`status-pill ${freshBadge.color}`} title={freshBadge.label}>
                      {freshBadge.label}
                    </span>
                  </td>
                  <td className="ms-cell ms-cell-progress">
                    <div className="progress-group">
                      <span className="progress-label">LONG</span>
                      <span className="progress-value">{longStage}/3</span>
                    </div>
                  </td>
                  <td className="ms-cell ms-cell-lamps">
                    <div className="lamps-row">
                      {longLamps.map((l, i) => (
                        <span key={i} className="ms-table-lamp" style={{ background: l.color }} title={l.title} />
                      ))}
                    </div>
                    <span className="stage-text" style={{ color: longLI.color }}>{longLI.name}</span>
                  </td>
                  <td className="ms-cell ms-cell-next">
                    {inst.long_next_condition ? (
                      <span className="next-text">{inst.long_next_condition}</span>
                    ) : (
                      <span className="next-text next-empty">—</span>
                    )}
                  </td>
                  <td className="ms-cell ms-cell-progress">
                    <div className="progress-group">
                      <span className="progress-label">SHORT</span>
                      <span className="progress-value">{shortStage}/3</span>
                    </div>
                  </td>
                  <td className="ms-cell ms-cell-lamps">
                    <div className="lamps-row">
                      {shortLamps.map((l, i) => (
                        <span key={i} className="ms-table-lamp" style={{ background: l.color }} title={l.title} />
                      ))}
                    </div>
                    <span className="stage-text" style={{ color: shortLI.color }}>{shortLI.name}</span>
                  </td>
                  <td className="ms-cell ms-cell-next">
                    {inst.short_next_condition ? (
                      <span className="next-text">{inst.short_next_condition}</span>
                    ) : (
                      <span className="next-text next-empty">—</span>
                    )}
                  </td>
                </tr>
              );
            })}
            {instruments.length === 0 && (
              <tr>
                <td colSpan={11} className="ms-empty">Brak instrumentów w rejestrze backendu.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="ms-legend">
        <h3>Legenda</h3>
        <div className="legend-item">
          <span className="lamp-dot" style={{ background: '#45e18c' }}></span>
          <span>Warunek spełniony (zielony)</span>
        </div>
        <div className="legend-item">
          <span className="lamp-dot" style={{ background: '#ff5147' }}></span>
          <span>Warunek niespełniony (czerwony)</span>
        </div>
        <div className="legend-item">
          <span className="lamp-dot" style={{ background: '#ffd474' }}></span>
          <span>Brak danych / nie wyliczono (żółty)</span>
        </div>
        <div className="legend-item">
          <span className="lamp-dot" style={{ background: '#6b6b6b' }}></span>
          <span>Brak danych (szary)</span>
        </div>
        <div className="legend-item">
          <span className="default-row"></span>
          <span>US500 — domyślny instrument (wyróżniony)</span>
        </div>
        <div className="legend-item">
          <span className="note-text">3/3 oznacza komplet warunków technicznych, nie automatyczną rekomendację transakcyjną.</span>
        </div>
      </div>

      <div className="ms-footer-note">
        Silnik w fazie testów - sygnały są podpowiedzią, nie rekomendacją. Wynik historyczny ok. 0R na transakcję.
      </div>
    </section>
  );
}