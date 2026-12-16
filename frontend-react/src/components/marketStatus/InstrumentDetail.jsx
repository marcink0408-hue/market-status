import React from 'react';

/**
 * InstrumentDetail — szczegóły instrumentu (EOD D1).
 *
 * Propy (zgodne z wywołaniem w App.jsx):
 *   symbol      string   — symbol instrumentu (np. us500)
 *   instruments array    — lista instrumentów z backendem
 *   timeframes  array    — dostępne unitramy czasowe (np. ["D1","W1"])
 *   onBack      function — callback powrotu do panelu
 *
 * Uwaga: poprzednia wersja komponentu miała uszkodzoną strukturę JSX
 * (niedomknięty div, zbędne nawiązania po .map, niepasujące zamknięcie section/div).
 * Poniższa wersja została przepisana w całości, tak aby każdy otwierający tag
 * miał dokładnie jedno zamknięcie i elementy były prawidłowo zagnieżdżone.
 */

const InstrumentDetail = ({ symbol, instruments, timeframes, onBack }) => {
  const inst = instruments.find((i) => i.symbol === symbol);

  // Brak instrumentu — stan pusty, ale poprawny JSX.
  if (!inst) {
    return (
      <section className="rp-detail">
        <header className="rp-detail-header">
          <div className="rp-detail-title">
            <h1>{symbol}</h1>
            <span className="rp-detail-symbol">Brak danych</span>
          </div>
        </header>
        <p className="rp-muted">Brak danych dla instrumentu {symbol}.</p>
        <button className="rp-btn-back" onClick={onBack}>
          ← Powrót do panelu
        </button>
      </section>
    );
  }

  const { name, price, change, changePercent, detail } = inst;

  const changeClass = change >= 0 ? 'rp-change-up' : 'rp-change-down';
  const sign = change >= 0 ? '+' : '';

  // Helper renderujący grupę lampek.
  const renderLamps = (lamps) => (
    <div className="rp-detail-lamps">
      {lamps.map((lamp) => (
        <div key={lamp.name} className="rp-detail-lamp">
          <div className="rp-detail-lamp-name">{lamp.name}</div>
          <div className={`rp-detail-lamp-status ${lamp.status}`}>
            {lamp.status}
          </div>
          {lamp.info && <div className="rp-detail-lamp-info">{lamp.info}</div>}
        </div>
      ))}
    </div>
  );

  // Helper renderujący wiersze etykieta → wartość.
  const renderRows = (rows) => (
    <div>
      {rows.map((row) => (
        <div key={row.label} className="rp-detail-row">
          <span className="rp-detail-label">{row.label}</span>
          <span className="rp-detail-value">{row.value}</span>
        </div>
      ))}
    </div>
  );

  // Helper renderujący poziomy (np. wsparcia/opory).
  const renderLevels = (levels) => (
    <div className="rp-detail-level">
      {levels.map((lvl) => (
        <div key={lvl.name} className="rp-detail-row">
          <span className="rp-detail-label">{lvl.name}</span>
          <span className="rp-detail-value">{lvl.value}</span>
        </div>
      ))}
    </div>
  );

  // Helper renderująca pojedynczą sekcję wewnątrz kolumny timeframe.
  const renderSection = (section) => {
    const type = section.type || 'rows';
    return (
      <div key={section.title} className="rp-detail-section">
        <h3>{section.title}</h3>
        {type === 'lamps' && renderLamps(section.lamps || [])}
        {type === 'rows' && renderRows(section.rows || [])}
        {type === 'levels' && renderLevels(section.levels || [])}
      </div>
    );
  };

  return (
    <section className="rp-detail">
      <header className="rp-detail-header">
        <div className="rp-detail-title">
          <h1>{name}</h1>
          <span className="rp-detail-symbol">{symbol}</span>
        </div>
        <div className="rp-detail-price">
          <span className="rp-detail-value">{price}</span>
          <span className={changeClass}>
            {sign}{change} ({sign}{changePercent}%)
          </span>
        </div>
      </header>

      {detail && detail.sections && detail.sections.length > 0 ? (
        <div className="rp-detail-columns">
          {timeframes.map((tf) => {
            const tfSections = detail.sections.filter((s) => s.tf === tf);
            if (tfSections.length === 0) {
              return null;
            }
            return (
              <div key={tf} className="rp-detail-col">
                <h2 className="rp-detail-tf">{tf}</h2>
                {tfSections.map((section) => renderSection(section))}
              </div>
            );
          })}
        </div>
      ) : (
        <p className="rp-muted">Brak szczegółów dla instrumentu {symbol}.</p>
      )}

      <button className="rp-btn-back" onClick={onBack}>
        ← Powrót do panelu
      </button>
    </section>
  );
};

export default InstrumentDetail;
