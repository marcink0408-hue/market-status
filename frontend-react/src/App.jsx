import { useState, useMemo } from 'react';
import { useMarketData } from './hooks/useMarketData.js';
import { usePublication } from './hooks/usePublication.js';
import { MAX_DATA_AGE_DAYS, formatSymbolName } from './config.js';
import { computeOpportunities } from './utils/opportunities.js';
import Header from './components/layout/Header.jsx';
import OkazjaBanners from './components/okazja/OkazjaBanners.jsx';
import MarketDashboard from './components/marketStatus/MarketDashboard.jsx';

export default function App() {
  const {
    demo,
    dataAgeWarning,
    lastBarDate,
  } = useMarketData();

  const {
    contract,
    error,
    fetchError,
    source,
    lastGood,
    isLoading,
    hasData,
    isLastGoodFallback,
    refresh: refreshPublication,
  } = usePublication();

  const instruments = contract ? contract.instruments : [];
  const readyInstruments = instruments.filter((i) => i.status === 'READY');
  const opportunities = computeOpportunities(instruments);

  const headerContext = null;

  if (isLoading) {
    return (
      <div className="app-shell min-h-screen text-text flex items-center justify-center p-6">
        <div className="text-center">
          <h2 className="text-lg font-bold">Ładowanie danych...</h2>
        </div>
      </div>
    );
  }

  if (!hasData && !contract) {
    return (
      <div className="app-shell min-h-screen text-text flex items-center justify-center p-6">
        <div className="text-center">
          <h2 className="text-lg font-bold text-red-400">Brak danych</h2>
          <p className="mb-4">{fetchError || error || 'Nie udało się wczytać danych rynku.'}</p>
          <button
            type="button"
            onClick={refreshPublication}
            className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded"
          >
            Spróbuj ponownie
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell min-h-screen text-text">
      {demo && (
        <div className="demo-banner">TRYB DEMO - dane przykładowe</div>
      )}
      {dataAgeWarning && !demo && (
        <div className="warning-banner">
          Dane mogą być nieaktualne (ostatnia świeca {lastBarDate}, próg {MAX_DATA_AGE_DAYS} dni).
        </div>
      )}
      <Header demo={demo} context={headerContext} />
      {readyInstruments.length > 0 && (
        <OkazjaBanners instruments={instruments} opportunities={opportunities} />
      )}

      <nav className="ms-nav" aria-label="Nawigacja główna">
        <button
          type="button"
          className="ms-nav-btn ms-nav-active"
        >
          Panel sytuacji rynkowej
        </button>
        <button
          type="button"
          onClick={refreshPublication}
          className="ms-nav-btn ms-nav-refresh"
        >
          ↻ Odśwież
        </button>
        <span className="ms-nav-source">
          Źródło: {source === 'current' ? 'aktualne' : source === 'last_good' ? 'ostatni poprawny stan' : 'brak'}
        </span>
      </nav>

      <main className="dashboard-enter w-full p-4 md:p-6 space-y-6">
        <MarketDashboard
          contract={contract}
        />
      </main>
    </div>
  );
}
