import { timeframeData } from '../../utils/market';

const STATUS_LABEL = {
  FORMING: 'FORMING — oczekiwanie na potwierdzenie',
  CONFIRMED: 'Struktura zakończona (nie sygnał wejścia)',
  INVALIDATED: 'Unieważniona',
  CANDIDATE: 'Obserwacja',
  EXPIRED: 'Wygasła',
};

const STATUS_COLOR = {
  FORMING: 'border-blue-500/30 text-blue-400 bg-blue-500/5',
  CONFIRMED: 'border-green-500/30 text-green-400 bg-green-500/5',
  INVALIDATED: 'border-red-500/30 text-red-400 bg-red-500/5',
  CANDIDATE: 'border-border text-muted bg-panel2',
  EXPIRED: 'border-border text-muted bg-panel2',
};

const DIRECTION_LABEL = {
  bullish: 'Wzrostowa',
  bearish: 'Spadkowa',
  neutral: 'Neutralna',
};

const DIRECTION_BADGE = {
  bullish: 'border border-green-500/30 text-green-400 bg-green-500/10',
  bearish: 'border border-red-500/30 text-red-400 bg-red-500/10',
  neutral: 'border border-border text-muted bg-panel2',
};

const normalizeName = (s) => String(s || '').toLowerCase().replace(/[_-]+/g, ' ').replace(/\s+/g, ' ').trim();

const PATTERN_ICON = {
  three_white_soldiers: '🟩',
  three_black_crows: '🟥',
  morning_star: '🌅',
  morning_doji_star: '🌄',
  evening_star: '🌇',
  evening_doji_star: '🌆',
  rising_three_methods: '📈',
  falling_three_methods: '📉',
};

const CandleSvg = ({ name, direction = 'bullish', recognized, total }) => {
  const color = direction === 'bearish' ? '#ff6376' : '#35d07f';
  const segments = [];
  for (let i = 0; i < total; i++) {
    const x = 12 + i * 22;
    const filled = i < recognized;
    segments.push(
      <rect key={i} x={x} y={20} width={16} height={20} rx="1"
        fill={filled ? color : 'transparent'}
        stroke={color} strokeWidth={filled ? 2 : 1} strokeDasharray={filled ? '' : '4,4'} />
    );
  }
  return (
    <svg viewBox="0 0 100 60" aria-hidden="true" className="w-16 h-12 mx-auto">
      {segments}
    </svg>
  );
};

export default function CandlePartialPatterns({ instrument }) {
  if (!instrument) return null;

  const entries = ['1D', '4H', '1H'].flatMap((timeframe) => {
    const partials = timeframeData(instrument, timeframe).candles_partial || [];
    return partials.map((p) => ({ ...p, timeframe }));
  });

  if (!entries.length) {
    return (
      <div className="border border-border rounded-lg bg-panel2 p-4">
        <div className="text-sm font-semibold mb-1">Częściowe formacje świecowe</div>
        <p className="text-muted text-sm">Brak nieukończonych formacji świecowych na interwałach 1D, 4H i 1H.</p>
        <p className="text-muted text-xs mt-2">Formacje częściowe nie są sygnałami LONG/SHORT.</p>
      </div>
    );
  }

  const statusOrder = { CONFIRMED: 0, FORMING: 1, INVALIDATED: 2, EXPIRED: 3, CANDIDATE: 4 };
  entries.sort((a, b) => {
    const sa = statusOrder[a.status] ?? 99;
    const sb = statusOrder[b.status] ?? 99;
    if (sa !== sb) return sa - sb;
    return Date.parse(b.detected_at || '') - Date.parse(a.detected_at || '');
  });

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 mb-2">
        <span className="text-sm font-semibold">🕯️ Częściowe formacje świecowe</span>
        <span className="px-2 py-0.5 rounded text-xs border border-border text-muted bg-panel2">
          Nie sygnał wejścia
        </span>
      </div>
      <div className="space-y-3">
        {entries.map((p, i) => {
          const isBullish = p.direction === 'bullish';
          const isBearish = p.direction === 'bearish';
          const statusKey = p.status;
          const isConfirmed = statusKey === 'CONFIRMED';
          const isForming = statusKey === 'FORMING';
          const icon = PATTERN_ICON[p.pattern] || '🕯️';

          return (
            <div key={i} className={`border rounded-lg bg-panel2 p-3 ${STATUS_COLOR[statusKey] || STATUS_COLOR.CANDIDATE}`}>
              <div className="flex items-start justify-between gap-3 mb-1">
                <div className="flex items-center gap-2">
                  <span className="text-lg">{icon}</span>
                  <div className="text-sm font-bold">{p.name} <span className="text-blue-300 text-xs">· {p.timeframe}</span></div>
                  <span className={`px-1.5 py-0.5 rounded text-xs ${DIRECTION_BADGE[p.direction] || DIRECTION_BADGE.neutral}`}>
                    {DIRECTION_LABEL[p.direction] || 'Neutralna'}
                  </span>
                  <span className={`px-1.5 py-0.5 rounded text-xs border ${isConfirmed ? 'border-green-500/30 text-green-400 bg-green-500/10' : isForming ? 'border-blue-500/30 text-blue-400 bg-blue-500/10' : 'border-border text-muted bg-panel2'}`}>
                    {STATUS_LABEL[statusKey] || statusKey}
                  </span>
                </div>
                <div className="text-right">
                  <div className="text-xs font-mono text-muted">{p.progress}</div>
                  <div className="text-[0.6rem] text-muted">{p.bar_index !== undefined ? `bar #${p.bar_index}` : '—'}</div>
                </div>
              </div>
              <p className="text-muted text-xs mb-2">{p.description}</p>
              <div className="space-y-1 text-xs">
                <div className="flex justify-between mb-1">
                  <span className="text-muted">Brakujący element:</span>
                  <span className="text-sm">{p.missing_element || '—'}</span>
                </div>
                {p.expected_next && Object.keys(p.expected_next).length > 0 && (
                  <div className="flex justify-between mb-1">
                    <span className="text-muted">Oczekiwana następna świeca:</span>
                    <span className="text-sm">{JSON.stringify(p.expected_next)}</span>
                  </div>
                )}
                {p.confirmation_conditions && p.confirmation_conditions.length > 0 && (
                  <div>
                    <span className="text-muted block mb-0.5">Warunki potwierdzenia:</span>
                    <ul className="list-disc list-inside text-sm text-muted space-y-0.5">
                      {p.confirmation_conditions.map((c, j) => <li key={j}>{c}</li>)}
                    </ul>
                  </div>
                )}
                {p.invalidation_conditions && p.invalidation_conditions.length > 0 && (
                  <div>
                    <span className="text-muted block mb-0.5">Warunki unieważnienia:</span>
                    <ul className="list-disc list-inside text-sm text-muted space-y-0.5">
                      {p.invalidation_conditions.map((c, j) => <li key={j}>{c}</li>)}
                    </ul>
                  </div>
                )}
                {p.invalidation_level != null && (
                  <div className="flex justify-between mb-1">
                    <span className="text-muted">Poziom unieważnienia:</span>
                    <span className="text-sm text-red-400">{p.invalidation_level}</span>
                  </div>
                )}
                {p.next_check_on && (
                  <div className="flex justify-between">
                    <span className="text-muted">Sprawdź ponownie:</span>
                    <span className="text-sm text-muted">{p.next_check_on}</span>
                  </div>
                )}
                {p.prediction && (
                  <div className="mt-3 pt-2 border-t border-border">
                    <div className="text-xs font-semibold text-muted mb-1 uppercase tracking-wider">
                      Predykcja brakującej świecy
                    </div>
                    {p.prediction.expected_direction && (
                      <div className="flex justify-between mb-1">
                        <span className="text-muted">Oczekiwany kierunek:</span>
                        <span className={`
                          text-sm ${p.prediction.expected_direction === 'bullish' ? 'text-green-400' : p.prediction.expected_direction === 'bearish' ? 'text-red-400' : 'text-muted'}
                        `}>
                          {p.prediction.expected_direction === 'bullish' ? 'Wzrostowa' : p.prediction.expected_direction === 'bearish' ? 'Spadkowa' : 'Neutralna'}
                        </span>
                      </div>
                    )}
                    {p.prediction.expected_geometry?.required && (
                      <div>
                        <span className="text-xs font-semibold text-muted block mb-0.5">
                          Wymagana geometria:
                        </span>
                        <p className="text-sm text-muted">{p.prediction.expected_geometry.required}</p>
                      </div>
                    )}
                    {p.prediction.expected_geometry?.typical && (
                      <div className="mt-1">
                        <span className="text-xs font-semibold text-muted block mb-0.5">
                          Typowe (niewymagane):
                        </span>
                        <p className="text-xs text-muted italic">{p.prediction.expected_geometry.typical}</p>
                      </div>
                    )}
                    {p.prediction.confirmation_threshold != null && (
                      <div className="flex justify-between mb-1">
                        <span className="text-muted">Próg potwierdzenia:</span>
                        <span className="text-sm">{p.prediction.confirmation_threshold}</span>
                      </div>
                    )}
                    <div className="flex justify-between mb-1">
                      <span className="text-muted">Obszar zakończenia:</span>
                      <span className="text-sm text-muted">brak (nie wyznaczany)</span>
                    </div>
                    {p.prediction.completion_area_reason && (
                      <div className="mt-1">
                        <span className="text-xs font-semibold text-muted block mb-0.5">
                          Uzasadnienie:
                        </span>
                        <p className="text-xs text-muted">{p.prediction.completion_area_reason}</p>
                      </div>
                    )}
                    <div className="flex justify-between mb-1">
                      <span className="text-muted">Unieważnienie przez knot:</span>
                      <span className="text-sm text-red-400">Nie (tylko zamknięcie)</span>
                    </div>
                    {p.prediction.invalidation_source && (
                      <div className="flex justify-between mb-1">
                        <span className="text-muted">Źródło poziomu:</span>
                        <span className="text-sm">{p.prediction.invalidation_source}</span>
                      </div>
                    )}
                    {p.invalidation_level != null && (
                      <div className="flex justify-between mb-1">
                        <span className="text-muted">Poziom unieważnienia:</span>
                        <span className="text-sm text-red-400">{p.invalidation_level}</span>
                      </div>
                    )}
                    <div className="text-xs text-muted mt-1">
                      Sam knot poza poziomem nie unieważnia formacji — liczy się wyłącznie zamknięcie świecy.
                    </div>
                  </div>
                )}
              </div>
              <div className="mt-2 flex items-center gap-2">
                <CandleSvg name={p.name} direction={p.direction} recognized={p.recognized} total={p.total} />
                <span className="text-xs text-muted ml-2">Diagram poglądowy (wypełnione = rozpoznane elementy)</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}