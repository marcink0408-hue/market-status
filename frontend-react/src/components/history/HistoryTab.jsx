import { formatDateShort } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';

const RESULT_LABELS = {
  TP: 'TP',
  SL: 'SL',
  TIME_EXIT: 'Czas',
  EXPIRED: 'Wygasły',
  PENDING: 'Oczekuje',
  OPEN: 'Otwarte',
};

export default function HistoryTab({ history }) {
  const signals = history ? history.signals : {};
  const stats = history ? history.stats : {};
  const items = Object.values(signals).sort(
    (a, b) => String(b.signal_bar_date || '').localeCompare(String(a.signal_bar_date || '')),
  );

  const resultLabel = (s) => {
    const st = s.status || '—';
    const r = s.result_r != null ? s.result_r.toFixed(2) : '—';
    return `${RESULT_LABELS[st] || st} ${st === 'TP' || st === 'SL' ? `· R: ${r}` : ''}`;
  };

  return (
    <section className="space-y-4" aria-labelledby="history-heading">
      <div className="section-heading">
        <span className="heading-line" aria-hidden="true" />
        <h2 id="history-heading">HISTORIA SYGNAŁÓW</h2>
        <span className="heading-line" aria-hidden="true" />
      </div>

      <div className="stats-row">
        <div className="stat-card">
          <div className="stat-value">{stats.total != null ? stats.total : 0}</div>
          <div className="stat-label">Łącznie sygnałów</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{stats.tp != null ? stats.tp : 0}</div>
          <div className="stat-label">TP</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{stats.sl != null ? stats.sl : 0}</div>
          <div className="stat-label">SL</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">
            {stats.time_exit != null ? stats.time_exit : 0}
          </div>
          <div className="stat-label">Czas / wygasłe</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">
            {stats.tp_pct != null ? stats.tp_pct : 0}%
          </div>
          <div className="stat-label">% TP</div>
        </div>
        <div className="stat-card">
          <div className="stat-value">{stats.avg_r != null ? stats.avg_r : 0}</div>
          <div className="stat-label">Średni R</div>
        </div>
      </div>

      <div className="table-wrap">
        <table className="history-table">
          <thead>
            <tr>
              <th>Data</th>
              <th>Instrument</th>
              <th>Setup</th>
              <th>Kierunek</th>
              <th>Wynik</th>
              <th>R</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} className="empty">Brak sygnałów w historii.</td>
              </tr>
            ) : (
              items.map((s) => (
                <tr key={`${s.symbol}+${s.signal_bar_date}`}>
                  <td>{formatDateShort(s.signal_bar_date)}</td>
                  <td>{formatSymbolName(s.symbol)}</td>
                  <td>{s.type || '—'}</td>
                  <td>{s.direction === 'LONG' ? 'Kupno' : s.direction === 'SHORT' ? 'Sprzedaż' : '—'}</td>
                  <td>{resultLabel(s)}</td>
                  <td>{s.result_r != null ? s.result_r.toFixed(2) : '—'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {stats.by_strategy && Object.keys(stats.by_strategy).length > 0 && (
        <div className="table-wrap">
          <table className="history-table">
            <thead>
              <tr>
                <th>Instrument</th>
                <th>Strategia</th>
                <th>Zamknięte</th>
                <th>avgR</th>
                <th>SE</th>
                <th>t</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(stats.by_strategy).map(([key, b]) => (
                <tr key={key}>
                  <td>{formatSymbolName(b.symbol)}</td>
                  <td>{b.strategy}</td>
                  <td>{b.n}</td>
                  <td>{b.avgR != null ? b.avgR.toFixed(2) : '—'}</td>
                  <td>{b.SE != null ? b.SE.toFixed(2) : '—'}</td>
                  <td>{b.t != null ? b.t.toFixed(2) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
