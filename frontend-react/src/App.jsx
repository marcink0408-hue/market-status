import { useState, useMemo } from 'react';
import { usePublication } from './hooks/usePublication.js';
import { INSTRUMENT_ORDER, DEFAULT_INSTRUMENT, INSTRUMENT_GROUPS, GROUP_LABELS } from './config.js';
import Header from './components/layout/Header.jsx';
import OpportunitiesBar from './components/layout/OpportunitiesBar.jsx';
import InstrumentGrid from './components/marketStatus/InstrumentGrid.jsx';
import InstrumentDetail from './components/marketStatus/InstrumentDetail.jsx';

const TIMEFRAMES = ['D1', 'W1', 'MN1'];

export default function App() {
  const {
    contract,
    error,
    fetchError,
    source,
    isLoading,
    hasData,
    refresh: refreshPublication,
  } = usePublication();

  const [timeframe, setTimeframe] = useState('D1');
  const [detailSymbol, setDetailSymbol] = useState(null);

  if (isLoading) {
    return (
      <div className="rp-app min-h-screen flex items-center justify-center p-6">
        <div className="rp-loading">
          <div className="rp-spinner"></div>
          <h2>Ładowanie danych rynku...</h2>
        </div>
      </div>
    );
  }

  if (!hasData && !contract) {
    return (
      <div className="rp-app min-h-screen flex items-center justify-center p-6">
        <div className="rp-error">
          <h2>Brak danych</h2>
          <p>{fetchError || error || 'Nie udało się wczytać danych rynku.'}</p>
          <button type="button" onClick={refreshPublication} className="rp-btn">
            Spróbuj ponownie
          </button>
        </div>
      </div>
    );
  }

  const instruments = contract ? contract.instruments : [];
  const ordered = [...instruments].sort((a, b) => {
    const ai = INSTRUMENT_ORDER.indexOf(a.symbol);
    const bi = INSTRUMENT_ORDER.indexOf(b.symbol);
    return (ai === -1 ? 999 : ai) - (bi === -1 ? 999 : bi);
  });

  const showDetail = detailSymbol != null;

  return (
    <div className="rp-app min-h-screen">
      <Header
        timeframe={timeframe}
        onTimeframeChange={setTimeframe}
        generatedAt={contract && contract.generated_at}
        onRefresh={refreshPublication}
        source={source}
      />

      {!showDetail && (
        <OpportunitiesBar
          instruments={ordered}
          timeframe={timeframe}
          INSTRUMENT_ORDER={INSTRUMENT_ORDER}
        />
      )}

      <main className="rp-main p-4 md:p-6 space-y-6">
        {!showDetail ? (
          <InstrumentGrid
            instruments={ordered}
            timeframe={timeframe}
            INSTRUMENT_GROUPS={INSTRUMENT_GROUPS}
            GROUP_LABELS={GROUP_LABELS}
            onSelect={setDetailSymbol}
          />
        ) : (
          <div className="rp-detail-wrapper">
            <button
              type="button"
              onClick={() => setDetailSymbol(null)}
              className="rp-btn-back"
              aria-label="Zamknij szczegóły"
            >
              ← Powrót do panelu
            </button>
            <InstrumentDetail
              symbol={detailSymbol}
              instruments={ordered}
              timeframes={TIMEFRAMES}
              onBack={() => setDetailSymbol(null)}
            />
          </div>
        )}
      </main>
    </div>
  );
}
