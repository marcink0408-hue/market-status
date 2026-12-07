import { useState, useEffect, useMemo, useRef } from 'react';
import { useMarketData, isDemo } from './hooks/useMarketData.js';
import { welcomeSummary } from './utils/welcome.js';
import { MAX_DATA_AGE_DAYS } from './config.js';
import Header from './components/layout/Header.jsx';
import WelcomeScreen from './components/layout/WelcomeScreen.jsx';
import InstrumentPanel from './components/instruments/InstrumentPanel.jsx';
import OkazjaBanners from './components/okazja/OkazjaBanners.jsx';
import OrderModal from './components/okazja/OrderModal.jsx';
import MainWorkspace from './components/workspace/MainWorkspace.jsx';

export default function App() {
  const {
    demo,
    instruments,
    readyInstruments,
    charts,
    chartLoading,
    chartError,
    state,
    status,
    error,
    dataAgeWarning,
    lastBarDate,
    refresh,
    loadChart,
  } = useMarketData();

  const opportunities = state?.opportunities || null;

  const [welcome, setWelcome] = useState(true);
  const [activeSymbol, setActiveSymbol] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedModalInstrument, setSelectedModalInstrument] = useState(null);
  const modalAutoOpened = useRef(false);

  const welcomeLine = welcomeSummary(instruments, lastBarDate);

  // Domyślny instrument wykresu: pierwszy READY (KANDYDAT przed OBSERWACJA),
  // gold w ostatniej kolejności.
  const defaultSymbol = useMemo(() => {
    const ready = instruments.filter((i) => i.status === 'READY');
    if (ready.length === 0) return instruments[0]?.symbol || null;
    const rank = (i) => {
      if (i.symbol === 'gold') return 100; // gold zawsze na końcu
      const e = i.signal?.evidence_status;
      return e === 'KANDYDAT' ? 0 : e === 'OBSERWACJA' ? 1 : 2;
    };
    return [...ready].sort((a, b) => rank(a) - rank(b))[0]?.symbol || null;
  }, [instruments]);

  // Nieozłożone sygnały READY: pomiń ekran powitalny.
  useEffect(() => {
    const pending = readyInstruments.find((i) => i.signal);
    if (pending && welcome) setWelcome(false);
  }, [readyInstruments, welcome]);

  // Błąd pobrania danych: komunikat "Brak danych" z przyciskiem "Spróbuj ponownie".
  if (status === 'error') {
    return (
      <div className="app-shell min-h-screen text-text flex items-center justify-center p-6">
        <div className="text-center">
          <h2 className="text-lg font-bold mb-2 text-red-400">Brak danych</h2>
          <p className="mb-4">{error || 'Nie udało się wczytać danych rynku.'}</p>
          <button
            type="button"
            onClick={refresh}
            className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded"
          >
            Spróbuj ponownie
          </button>
        </div>
      </div>
    );
  }

  // Ładowanie: ekran ładowania.
  if (status === 'loading') {
    return (
      <div className="app-shell min-h-screen text-text flex items-center justify-center p-6">
        <div className="text-center">
          <h2 className="text-lg font-bold">Ładowanie danych...</h2>
        </div>
      </div>
    );
  }

  // Dane załadowane: decyzja o powitaniu.
  if (welcome && !readyInstruments.some((i) => i.signal)) {
    return <WelcomeScreen onEnter={() => setWelcome(false)} summary={welcomeLine} />;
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
      <Header demo={demo} />
      {readyInstruments.length > 0 && (
        <OkazjaBanners
          instruments={readyInstruments}
          opportunities={opportunities}
          onEnter={(inst) => {
            setModalOpen(true);
            setSelectedModalInstrument(inst);
          }}
        />
      )}
      {modalOpen && selectedModalInstrument && selectedModalInstrument.order_ticket && (
        <OrderModal
          instrument={selectedModalInstrument}
          onClose={() => setModalOpen(false)}
        />
      )}
      <main className="dashboard-enter w-full max-w-[1800px] mx-auto p-4 md:p-6 space-y-8">
        <InstrumentPanel
          instruments={instruments}
          activeSymbol={activeSymbol || defaultSymbol}
          onSelect={(instrument) => setActiveSymbol(instrument.symbol)}
        />
        <MainWorkspace
          instruments={instruments}
          activeSymbol={activeSymbol || defaultSymbol}
          charts={charts}
          chartLoading={chartLoading}
          chartError={chartError}
          loadChart={(symbol) => void loadChart(symbol)}
        />
      </main>
    </div>
  );
}
