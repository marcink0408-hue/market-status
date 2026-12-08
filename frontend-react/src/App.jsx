import { useState, useEffect, useMemo } from 'react';
import { useMarketData, isDemo } from './hooks/useMarketData.js';
import { usePublication } from './hooks/usePublication.js';
import { welcomeSummary } from './utils/welcome.js';
import { MAX_DATA_AGE_DAYS } from './config.js';
import { computeOpportunities } from './utils/opportunities.js';
import Header from './components/layout/Header.jsx';
import WelcomeScreen from './components/layout/WelcomeScreen.jsx';
import OkazjaBanners from './components/okazja/OkazjaBanners.jsx';
import MarketDashboard from './components/marketStatus/MarketDashboard.jsx';
import InstrumentDetail from './components/marketStatus/InstrumentDetail.jsx';
import SignalsPanel from './components/marketStatus/SignalsPanel.jsx';
import MonitoringPanel from './components/marketStatus/MonitoringPanel.jsx';
import ResearchPanel from './components/marketStatus/ResearchPanel.jsx';

export default function App() {
  const {
    demo,
    charts,
    chartLoading,
    chartError,
    loadChart,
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

  const [welcome, setWelcome] = useState(true);
  const [view, setView] = useState('dashboard');
  const [activeSymbol, setActiveSymbol] = useState(null);

  const welcomeLine = welcomeSummary(instruments, lastBarDate);

  const defaultSymbol = useMemo(() => {
    const ready = instruments.filter((i) => i.status === 'READY');
    if (ready.length === 0) return instruments[0]?.symbol || null;
    const rank = (i) => {
      if (i.symbol === 'gold') return 100;
      const e = i.signal?.evidence_status;
      return e === 'KANDYDAT' ? 0 : e === 'OBSERWACJA' ? 1 : 2;
    };
    return [...ready].sort((a, b) => rank(a) - rank(b))[0]?.symbol || null;
  }, [instruments]);

  useEffect(() => {
    const pending = readyInstruments.find((i) => i.signal);
    if (pending && welcome) setWelcome(false);
  }, [readyInstruments, welcome]);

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

  if (welcome && !readyInstruments.some((i) => i.signal)) {
    return <WelcomeScreen onEnter={() => setWelcome(false)} summary={welcomeLine} />;
  }

  const isInstrumentView = view === 'instrument' && activeSymbol;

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
      <Header demo={demo} />
      {readyInstruments.length > 0 && (
        <OkazjaBanners instruments={instruments} opportunities={opportunities} />
      )}

      <nav className="ms-nav" aria-label="Nawigacja główna">
        <button
          type="button"
          onClick={() => { setView('dashboard'); setActiveSymbol(null); }}
          className={`ms-nav-btn ${view === 'dashboard' ? 'ms-nav-active' : ''}`}
        >
          Panel sytuacji rynkowej
        </button>
        <button
          type="button"
          onClick={() => { setView('signals'); setActiveSymbol(null); }}
          className={`ms-nav-btn ${view === 'signals' ? 'ms-nav-active' : ''}`}
        >
          Sygnały i cykl życia
        </button>
        <button
          type="button"
          onClick={() => { setView('monitoring'); setActiveSymbol(null); }}
          className={`ms-nav-btn ${view === 'monitoring' ? 'ms-nav-active' : ''}`}
        >
          Monitoring i wiarygodność
        </button>
        <button
          type="button"
          onClick={() => { setView('research'); setActiveSymbol(null); }}
          className={`ms-nav-btn ${view === 'research' ? 'ms-nav-active' : ''}`}
        >
          Research i jakość strategii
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

      <main className="dashboard-enter w-full max-w-[1800px] mx-auto p-4 md:p-6 space-y-8">
        {isInstrumentView ? (
          <InstrumentDetail
            activeSymbol={activeSymbol}
            onBack={() => { setView('dashboard'); setActiveSymbol(null); }}
          />
        ) : view === 'signals' ? (
          <SignalsPanel contract={contract} />
        ) : view === 'monitoring' ? (
          <MonitoringPanel contract={contract} />
        ) : view === 'research' ? (
          <ResearchPanel contract={contract} />
        ) : (
          <MarketDashboard
            contract={contract}
            onSelect={(symbol) => { setView('instrument'); setActiveSymbol(symbol); }}
          />
        )}
      </main>
    </div>
  );
}
