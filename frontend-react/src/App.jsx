import { useState, useEffect, useCallback, useRef } from 'react';
import { useMarketData, isDemo } from './hooks/useMarketData.js';
import { welcomeSummary } from './utils/welcome.js';
import {
  XSTATION_URL,
  MAX_DATA_AGE_DAYS,
  FOOTER_NOTE,
  LOCALSTORAGE,
} from './config.js';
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
    history,
    status,
    error,
    dataAgeWarning,
    lastBarDate,
    refresh,
    loadChart,
  } = useMarketData();

  const [welcome, setWelcome] = useState(true);
  const [activeSymbol, setActiveSymbol] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedModalInstrument, setSelectedModalInstrument] = useState(null);
  const [submitted, setSubmitted] = useState({});
  const modalAutoOpened = useRef(false);

  // localStorage: tylko sygnały złożone (kapitał i ryzyko usunięte z UI)
  useEffect(() => {
    try {
      const submitted = {};
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key && key.startsWith(LOCALSTORAGE.SUBMITTED)) submitted[key] = true;
      }
      setSubmitted(submitted);
    } catch (e) {
      // localStorage niedostępny — działamy bez trwałości
    }
  }, []);

  const pendingInstruments = readyInstruments.filter(
    (i) => i.signal && !submitted[`${i.symbol}+${i.signal.signal_bar_date}`],
  );

  const pendingCount = pendingInstruments.length;
  const pendingInstrument = pendingInstruments[0] || null;

  const welcomeLine = welcomeSummary(instruments, lastBarDate);

  // Nieozłożone sygnały READY: pomiń ekran powitalny (nawet jeśli welcome jeszcze true).
  useEffect(() => {
    if (pendingInstrument && welcome) {
      setWelcome(false);
    }
  }, [pendingInstrument, welcome]);

  // Nieozłożony sygnał READY: od razu otwórz modal z panelem zlecenia (raz w sesji).
  useEffect(() => {
    if (status === 'ready' && pendingInstrument && !modalAutoOpened.current) {
      modalAutoOpened.current = true;
      setModalOpen(true);
    }
  }, [status, pendingInstrument]);

  const isSubmitted = useCallback(
    (instrument) => {
      if (!instrument.signal) return false;
      return submitted[`${instrument.symbol}+${instrument.signal.signal_bar_date}`] === true;
    },
    [submitted],
  );

  const handleMarkSubmitted = useCallback(
    (instrument) => {
      if (!instrument.signal) return;
      // Tryb demo: UI aktualizowane (baner znika), ale nic nie trafia do localStorage.
      if (!isDemo()) {
        try {
          localStorage.setItem(
            `${LOCALSTORAGE.SUBMITTED}${instrument.symbol}+${instrument.signal.signal_bar_date}`,
            '1',
          );
        } catch (e) {
          // localStorage niedostępny
        }
      }
      setSubmitted((prev) => ({
        ...prev,
        [`${instrument.symbol}+${instrument.signal.signal_bar_date}`]: true,
      }));
      setModalOpen(false);
    },
    [],
  );

  const handleEnterOrder = useCallback(
    (instrument) => {
      if (instrument && XSTATION_URL) {
        void window.open(XSTATION_URL, '_blank');
      }
    },
    [],
  );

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
  if (welcome && !pendingInstrument) {
    return <WelcomeScreen onEnter={() => setWelcome(false)} summary={welcomeLine} />;
  }

  const title = pendingCount > 0 ? `(${pendingCount}) Market Status` : 'Market Status';

  return (
    <div className="app-shell min-h-screen text-text">
      {demo && (
        <div className="demo-banner">
          TRYB DEMO - dane przykładowe
        </div>
      )}
      {dataAgeWarning && !demo && (
        <div className="warning-banner">
          Dane mogą być nieaktualne (ostatnia świeca {lastBarDate}, próg {MAX_DATA_AGE_DAYS} dni).
        </div>
      )}
      <Header
        overallStatus={status}
        error={error}
        refresh={refresh}
        demo={demo}
        pendingCount={pendingCount}
        title={title}
      />
      {pendingInstruments.length > 0 && !isSubmitted(pendingInstruments[0]) && (
        <OkazjaBanners
          instruments={pendingInstruments}
          onEnter={(inst) => { setModalOpen(true); setSelectedModalInstrument(inst); }}
        />
      )}
      {modalOpen && selectedModalInstrument && selectedModalInstrument.order_ticket && (
        <OrderModal
          instrument={selectedModalInstrument}
          onEnterOrder={() => handleEnterOrder(selectedModalInstrument)}
          onMarkSubmitted={() => handleMarkSubmitted(selectedModalInstrument)}
          onClose={() => setModalOpen(false)}
          xStationUrl={XSTATION_URL}
        />
      )}
      <main className="dashboard-enter w-full max-w-[1800px] mx-auto p-4 md:p-6 space-y-8">
        <InstrumentPanel
          instruments={instruments}
          activeSymbol={activeSymbol}
          onSelect={setActiveSymbol}
          submitted={submitted}
        />
        <MainWorkspace
          instruments={instruments}
          activeSymbol={activeSymbol}
          charts={charts}
          chartLoading={chartLoading}
          chartError={chartError}
          history={history}
          loadChart={(symbol) => void loadChart(symbol)}
        />
        <footer className="mt-6 pt-4 border-t border-border/30 text-[0.6rem] leading-relaxed text-[var(--text-muted)] px-2">
          {FOOTER_NOTE}
        </footer>
      </main>
    </div>
  );
}

