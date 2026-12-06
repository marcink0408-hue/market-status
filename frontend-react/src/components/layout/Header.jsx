import { formatSymbolName } from '../../config.js';

function RefreshIcon({ spinning }) {
  return <svg viewBox="0 0 24 24" className={`h-5 w-5 ${spinning ? 'animate-spin' : ''}`} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M20 6v5h-5M4 18v-5h5" /><path d="M6.1 9A7 7 0 0 1 18 6l2 5M4 13l2 5a7 7 0 0 0 11.9-3" /></svg>;
}

export default function Header({
  overallStatus,
  error,
  refresh,
  capital,
  riskPct,
  onSetCapital,
  onSetRiskPct,
  demo,
  pendingCount,
  title,
}) {
  const status = overallStatus === 'error'
    ? { label: 'BŁĄD', className: 'status-error' }
    : overallStatus === 'loading'
      ? { label: 'ŁADOWANIE', className: 'status-wait' }
      : { label: 'GO', className: 'status-go' };

  return (
    <header className="main-header">
      <div className="flex items-center gap-3">
        <div className="header-mark" aria-hidden="true">M</div>
        <span className="hidden text-[0.65rem] font-bold uppercase tracking-[0.25em] text-[var(--text-muted)] sm:block">Trading<br />Dashboard</span>
      </div>
      <h1 className="main-title">
        MARCIN <span>–</span> MÓJ XTB
        {demo ? (
          <span className="text-red-400 font-normal ml-2 tracking-normal whitespace-nowrap">· TRYB DEMO</span>
        ) : null}
        <span className="text-[var(--text-muted)] font-normal ml-2 tracking-normal whitespace-nowrap">
          | {title}
        </span>
      </h1>
      <div className="flex items-center justify-end gap-2 md:gap-3">
        <div className="flex items-center gap-3">
          <span className={`status-tile ${status.className}`} title={error || 'Dane gotowe'}>
            {status.label}
          </span>
          <button className="refresh-button" type="button" onClick={refresh} aria-label="Odśwież dane">
            <RefreshIcon /><span>ODŚWIEŻ</span>
          </button>
        </div>
        <div className="settings">
          <label className="settings-label">Kapitał (PLN)</label>
          <input
            type="number"
            className="settings-input"
            value={capital}
            onChange={(e) => onSetCapital(e.target.value)}
            min="0"
            step="100"
          />
          <label className="settings-label">Ryzyko %</label>
          <input
            type="number"
            className="settings-input"
            value={riskPct}
            onChange={(e) => onSetRiskPct(e.target.value)}
            min="0"
            step="0.1"
          />
          <span className="settings-unit">%</span>
        </div>
      </div>
      {error && <p className="col-span-full text-center text-xs text-red-300" role="alert">{error}</p>}
    </header>
  );
}
