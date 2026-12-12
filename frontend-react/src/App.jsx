import { useState, useEffect, useMemo } from 'react';
import { useMarketData } from './hooks/useMarketData.js';
import { welcomeSummary } from './utils/welcome.js';
import { MAX_DATA_AGE_DAYS } from './config.js';
import Header from './components/layout/Header.jsx';
import WelcomeScreen from './components/layout/WelcomeScreen.jsx';
import InstrumentPanel from './components/instruments/InstrumentPanel.jsx';
import OkazjaBanners from './components/okazja/OkazjaBanners.jsx';
import MainWorkspace from './components/workspace/MainWorkspace.jsx';
import { useAuth } from './context/AuthContext.jsx';

function ConfigErrorScreen() {
  const { configError } = useAuth();
  return (
    <div className="app-shell min-h-screen text-primary flex items-center justify-center p-lg">
      <div className="card w-full max-w-md p-xl text-center">
        <div className="header-mark mx-auto mb-md" aria-hidden="true">⚠</div>
        <h1 className="text-xl font-bold mb-sm text-error">Brak konfiguracji Firebase</h1>
        <p className="mb-xl text-muted">{configError}</p>
        <p className="text-xs text-muted">Skonfiguruj zmienne VITE_FIREBASE_* w GitHub Secrets lub pliku .env.</p>
      </div>
    </div>
  );
}

function LoginScreen() {
  const { signInWithGoogle, loading, isConfigured, authError } = useAuth();

  if (!isConfigured) return <ConfigErrorScreen />;

  return (
    <div className="app-shell min-h-screen text-primary flex items-center justify-center p-lg">
      <div className="card w-full max-w-md p-xl text-center">
        <div className="header-mark mx-auto mb-md" aria-hidden="true">M</div>
        <h1 className="text-xl font-bold mb-sm">MARCIN PLATFORM</h1>
        <p className="mb-xl text-muted">Zaloguj się przez Google, aby uzyskać dostęp do Market Status.</p>
        {authError && (
          <p className="mb-md text-error text-sm">{authError}</p>
        )}
        <button
          type="button"
          onClick={signInWithGoogle}
          disabled={loading}
          className="btn btn-primary btn-block mb-sm"
        >
          {loading ? 'Ładowanie…' : 'Zaloguj przez Google'}
        </button>
        <p className="text-xs text-muted">Tylko dla właściciela ekosystemu MARCIN PLATFORM.</p>
      </div>
    </div>
  );
}

export default function App() {
  const { user, loading, idToken, isConfigured } = useAuth();

  if (!isConfigured) return <ConfigErrorScreen />;

  if (loading) {
    return (
      <div className="app-shell min-h-screen text-primary flex items-center justify-center p-lg">
        <div className="text-center">
          <h2 className="text-lg font-bold">Inicjalizacja sesji…</h2>
        </div>
      </div>
    );
  }

  if (!user) {
    return <LoginScreen />;
  }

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

  if (status === 'error') {
    return (
      <div className="app-shell min-h-screen text-primary flex items-center justify-center p-md">
        <div className="text-center">
          <h2 className="text-lg font-bold mb-sm text-error">Brak danych</h2>
          <p className="mb-md">{error || 'Nie udało się wczytać danych rynku.'}</p>
          <button
            type="button"
            onClick={refresh}
            className="btn btn-primary"
          >
            Spróbuj ponownie
          </button>
        </div>
      </div>
    );
  }

  if (status === 'loading') {
    return (
      <div className="app-shell min-h-screen text-primary flex items-center justify-center p-md">
        <div className="text-center">
          <h2 className="text-lg font-bold">Ładowanie danych...</h2>
        </div>
      </div>
    );
  }

  if (welcome && !readyInstruments.some((i) => i.signal)) {
    return <WelcomeScreen onEnter={() => setWelcome(false)} summary={welcomeLine} />;
  }

  return (
    <div className="app-shell min-h-screen text-primary">
      {demo && (
        <div className="demo-banner">TRYB DEMO - dane przykładowe</div>
      )}
      {dataAgeWarning && !demo && (
        <div className="warning-banner">
          Dane mogą być nieaktualne (ostatnia świeca {lastBarDate}, próg {MAX_DATA_AGE_DAYS} dni).
        </div>
      )}
      <Header demo={demo} user={user} idToken={idToken} />
      {readyInstruments.length > 0 && (
        <OkazjaBanners instruments={readyInstruments} opportunities={opportunities} />
      )}
      <main className="dashboard-enter w-full max-w-\\[1800px\\] mx-auto p-lg md:p-xl space-y-xl">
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