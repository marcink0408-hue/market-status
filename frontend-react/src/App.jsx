import { useState, useEffect, useCallback, useRef } from 'react';
import { useMarketData, isDemo } from './hooks/useMarketData.js';
import { welcomeSummary } from './utils/welcome.js';
import {
  XSTATION_URL,
  DEFAULT_CAPITAL,
  DEFAULT_RISK_PCT,
  MAX_DATA_AGE_DAYS,
  FOOTER_NOTE,
  LOCALSTORAGE,
} from './config.js';
import Header from './components/layout/Header.jsx';
import WelcomeScreen from './components/layout/WelcomeScreen.jsx';
import InstrumentPanel from './components/instruments/InstrumentPanel.jsx';
import OkazjaBanner from './components/okazja/OkazjaBanner.jsx';
import OrderModal from './components/okazja/OrderModal.jsx';
import MainWorkspace from './components/workspace/MainWorkspace.jsx';

export default function App() {
  const {
    demo,
    instruments,
    readyInstruments,
    charts,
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
  const [capital, setCapital] = useState(DEFAULT_CAPITAL);
  const [riskPct, setRiskPct] = useState(DEFAULT_RISK_PCT);
  const [submitted, setSubmitted] = useState({});
  const modalAutoOpened = useRef(false);

  // localStorage: kapitał i ryzyko (tylko przeglądarka, nigdy repo)
  useEffect(() => {
    try {
      const c = localStorage.getItem(LOCALSTORAGE.CAPITAL);
      if (c != null) setCapital(Number(c) || DEFAULT_CAPITAL);
      const r = localStorage.getItem(LOCALSTORAGE.RISK_PCT);
      if (r != null) setRiskPct(Number(r) || DEFAULT_RISK_PCT);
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

  const pendingCount = readyInstruments.filter(
    (i) => i.signal && !submitted[`${i.symbol}+${i.signal.signal_bar_date}`],
  ).length;

  const pendingInstrument = readyInstruments.find(
    (i) => i.signal && !submitted[`${i.symbol}+${i.signal.signal_bar_date}`],
  );

  const welcomeLine = welcomeSummary(instruments, lastBarDate);

  // Nieozłożony sygnał READY: pomiń ekran powitalny (nawet jeśli welcome jeszcze true).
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

  const handleEnterOrder = useCallback(() => {
    if (pendingInstrument && XSTATION_URL) {
      void window.open(XSTATION_URL, '_blank');
    }
  }, [pendingInstrument]);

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
        capital={capital}
        riskPct={riskPct}
        onSetCapital={(v) => {
          setCapital(v);
          try { localStorage.setItem(LOCALSTORAGE.CAPITAL, String(v)); } catch (e) {}
        }}
        onSetRiskPct={(v) => {
          setRiskPct(v);
          try { localStorage.setItem(LOCALSTORAGE.RISK_PCT, String(v)); } catch (e) {}
        }}
        demo={demo}
        pendingCount={pendingCount}
        title={title}
      />
      {pendingInstrument && !isSubmitted(pendingInstrument) && (
        <OkazjaBanner instrument={pendingInstrument} onEnter={() => setModalOpen(true)} />
      )}
      {modalOpen && pendingInstrument && pendingInstrument.order_ticket && (
        <OrderModal
          instrument={pendingInstrument}
          capital={capital}
          riskPct={riskPct}
          onSetCapital={(v) => {
            setCapital(v);
            try { localStorage.setItem(LOCALSTORAGE.CAPITAL, String(v)); } catch (e) {}
          }}
          onSetRiskPct={(v) => {
            setRiskPct(v);
            try { localStorage.setItem(LOCALSTORAGE.RISK_PCT, String(v)); } catch (e) {}
          }}
          onEnterOrder={handleEnterOrder}
          onMarkSubmitted={() => handleMarkSubmitted(pendingInstrument)}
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

