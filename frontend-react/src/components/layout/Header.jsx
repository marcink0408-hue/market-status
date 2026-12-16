export default function Header({ timeframe, onTimeframeChange, generatedAt, onRefresh, source }) {
  const tfLabels = { D1: 'D1', W1: 'W1', MN1: 'MN1' };

  return (
    <header className="rp-header">
      <div className="rp-header-inner">
        <div className="rp-brand">
          <div className="rp-mark">M</div>
          <div className="rp-brand-text">
            <div className="rp-brand-main">MARCIN – MÓJ XTB</div>
            <div className="rp-brand-sub">Skaner sygnałów EOD D1</div>
          </div>
        </div>

        <div className="rp-header-center">
          <div className="rp-tf-group">
            <span className="rp-tf-label">Interwał</span>
            <div className="rp-tf-toggle">
              {['D1', 'W1', 'MN1'].map(tf => (
                <button
                  key={tf}
                  type="button"
                  className={`rp-tf-btn ${timeframe === tf ? 'rp-tf-active' : ''}`}
                  onClick={() => onTimeframeChange(tf)}
                >
                  {tfLabels[tf]}
                </button>
              ))}
            </div>
          </div>

          <div className="rp-status-row">
            <span className="rp-status-dot"></span>
            <span className="rp-status-text">
              Aktualizacja: {generatedAt ? new Date(generatedAt).toLocaleString('pl-PL', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—'}
            </span>
            <span className="rp-source-tag">
              Źródło: {source === 'current' ? 'aktualne' : source === 'last_good' ? 'ostatni poprawny stan' : 'brak'}
            </span>
          </div>

          <button type="button" onClick={onRefresh} className="rp-btn-refresh">
            ↻ Odśwież
          </button>
        </div>
      </div>
    </header>
  );
}
