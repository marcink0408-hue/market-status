import { useState } from 'react';
import { getCandlePatterns } from '../../utils/market';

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

const STATUS_COLOR = {
  CONFIRMED: 'border border-green-500/30 text-green-400 bg-green-500/10',
  FORMING: 'border border-blue-500/30 text-blue-400 bg-green-500/10',
  INVALIDATED: 'border border-red-500/30 text-red-400 bg-red-500/10',
  CANDIDATE: 'border border-border text-muted bg-panel2',
  EXPIRED: 'border border-border text-muted bg-panel2',
};

const PATTERN_ICON = {
  hammer: '🔨', shooting_star: '🌠', doji: '➕', inverted_hammer: '🌠',
  hanging_man: '🔨', dragonfly_doji: '🪰', gravestone_doji: '🪦',
  spinning_top: '🌀', marubozu: '📊',
  bullish_engulfing: '🟩', bearish_engulfing: '🟥',
  piercing_line: '🔺', dark_cloud_cover: '🔻',
  bullish_harami: '🟫', bearish_harami: '🟫',
  tweezer_bottom: '🪝', tweezer_top: '🪝', matching_low: '🟰', kicking: '⚡',
  three_inside_up: '3⃣', three_inside_down: '3⃣',
  three_outside_up: '3⃣', three_outside_down: '3⃣',
  three_line_strike: '4⃣', abandoned_baby: '👶',
  three_white_soldiers: '🟩🟩🟩', three_black_crows: '🟥🟥🟥',
  morning_star: '🌅', morning_doji_star: '🌄',
  evening_star: '🌇', evening_doji_star: '🌆',
  rising_three_methods: '📈', falling_three_methods: '📉',
};

const iconFor = (patternId) => PATTERN_ICON[patternId] || '🕯️';

const hasValue = (v) => v != null && v !== '' && v !== '-';

const formatDetected = (iso) => {
  if (!iso || iso === '-') return '-';
  const t = Number(new Date(String(iso).replace(' ', 'T')));
  return Number.isFinite(t) ? t.toLocaleString('pl-PL', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  }) : '-';
};

const CandleSvg = ({ name, direction = 'bullish', recognized, total }) => {
  const color = direction === 'bearish' ? '#ff6376' : '#35d07f';
  const count = Number.isFinite(Number(total)) ? Number(total) : 1;
  const rec = Number.isFinite(Number(recognized)) ? Number(recognized) : count;
  const segments = [];
  for (let i = 0; i < count; i++) {
    const x = 12 + i * 22;
    const filled = i < rec;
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

function ciaLiczba(n) {
  return n === 1 ? 'cie' : n >= 2 && n <= 4 ? 'cia' : 'cji';
}

export default function CandlePatterns({ instrument, patterns, symbol, timeframe }) {
  if (!symbol) return null;

  const list = getCandlePatterns(patterns, symbol, timeframe);
  if (!list.length) {
    return (
      <div className="border border-border rounded-lg bg-panel2 p-4">
        <div className="text-sm font-semibold mb-1">Formacje świecowe</div>
        <p className="text-muted text-sm">Brak wykrytych formacji świecowych dla {symbol} · {timeframe}.</p>
      </div>
    );
  }

  const byFamily = new Map();
  list.forEach((r) => {
    const pid = r.pattern_id && r.pattern_id !== '-' ? r.pattern_id : (r.id || '-');
    if (!byFamily.has(pid)) byFamily.set(pid, []);
    byFamily.get(pid).push(r);
  });
  const families = [...byFamily.entries()].sort((a, b) => a[0].localeCompare(b[0]));

  const [openFamilies, setOpenFamilies] = useState(new Set());

  const toggleFamily = (pid) => {
    setOpenFamilies((prev) => {
      const next = new Set(prev);
      if (next.has(pid)) next.delete(pid);
      else next.add(pid);
      return next;
    });
  };

  const familyRows = families.map(([pid, detections]) => {
    const isOpen = openFamilies.has(pid);
    const first = detections[0];
    const latest = [...detections].sort(
      (a, b) => Date.parse(b.detected_at || '') - Date.parse(a.detected_at || '')
    )[0];
    return (
      <div key={pid} className="border border-border rounded-lg bg-panel2 overflow-hidden">
        <div
          onClick={() => toggleFamily(pid)}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => e.key === 'Enter' && toggleFamily(pid)}
          className="flex items-center justify-between gap-3 px-3 py-2 cursor-pointer hover:bg-panel3"
        >
          <div className="flex items-center gap-2">
            <span className="text-lg">{iconFor(pid)}</span>
            <div className="text-sm font-bold">{first.name || pid}</div>
            <span className={`px-1.5 py-0.5 rounded text-xs border ${DIRECTION_BADGE[latest.direction] || DIRECTION_BADGE.neutral}`}>
              {DIRECTION_LABEL[latest.direction] || '-'}
            </span>
            <span className="text-xs font-mono text-muted">{latest.pattern_id}</span>
          </div>
          <div className="text-right text-xs text-muted">
            {detections.length} wykry{ciaLiczba(detections.length)} · {latest.timeframe}
          </div>
          <span className={`text-xs ${isOpen ? 'text-green-400' : 'text-muted'}`} aria-hidden="true">
            {isOpen ? '▼' : '▶'}
          </span>
        </div>
        {isOpen && (
          <div className="divide-y divide-border border-t border-border">
            {detections.map((d) => (
              <div key={d.id} className="px-3 py-3">
                <div className="flex items-start justify-between gap-3 mb-1">
                  <div className="flex items-center gap-2">
                    <span className="text-lg">{iconFor(d.pattern_id)}</span>
                    <div className="text-sm font-bold">{d.name || d.pattern_id}</div>
                    <span className={`px-1.5 py-0.5 rounded text-xs border ${STATUS_COLOR[d.status] || STATUS_COLOR.CANDIDATE}`}>
                      {d.status}
                    </span>
                  </div>
                  <div className="text-right">
                    {hasValue(d.candle_count) && (
                      <div className="text-xs font-mono text-muted">{d.candle_count} świece</div>
                    )}
                    {hasValue(d.detected_at) && (
                      <div className="text-[0.6rem] text-muted">{formatDetected(d.detected_at)}</div>
                    )}
                  </div>
                <div className="space-y-1 text-xs text-muted">
                  {hasValue(d.description) && (
                    <div className="flex justify-between">
                      <span className="text-muted">Opis:</span>
                      <span className="text-sm">{d.description}</span>
                    </div>
                  )}
                  {hasValue(d.progress) && !(d.candle_count === 1) && (
                    <div className="flex justify-between">
                      <span className="text-muted">Postęp:</span>
                      <span className="text-sm">{d.progress}</span>
                    </div>
                  )}
                  {hasValue(d.invalidation_level) && (
                    <div className="flex justify-between">
                      <span className="text-muted">Poziom unieważnienia:</span>
                      <span className="text-sm text-red-400">{d.invalidation_level}</span>
                    </div>
                  )}
                  {d.confirmation_conditions && d.confirmation_conditions.length > 0 && (
                    <div>
                      <span className="text-muted block mb-0.5">Warunki potwierdzenia:</span>
                      <ul className="list-disc list-inside text-sm text-muted space-y-0.5">
                        {d.confirmation_conditions.map((c, j) => <li key={j}>{c}</li>)}
                      </ul>
                    </div>
                  )}
                  {d.invalidation_conditions && d.invalidation_conditions.length > 0 && (
                    <div>
                      <span className="text-muted block mb-0.5">Warunki unieważnienia:</span>
                      <ul className="list-disc list-inside text-sm text-muted space-y-0.5">
                        {d.invalidation_conditions.map((c, j) => <li key={j}>{c}</li>)}
                      </ul>
                    </div>
                  )}
                  {d.expected_next && Object.keys(d.expected_next).length > 0 && (
                    <div className="flex justify-between">
                      <span className="text-muted">Oczekiwana następna świeca:</span>
                      <span className="text-sm">{JSON.stringify(d.expected_next)}</span>
                    </div>
                  )}
                  {d.prediction && Object.keys(d.prediction).length > 0 && (
                    <div className="mt-2 pt-2 border-t border-border">
                      <div className="text-xs font-semibold text-muted mb-1 uppercase tracking-wider">Predykcja</div>
                      {hasValue(d.prediction.expected_direction) && (
                        <div className="flex justify-between mb-1">
                          <span className="text-muted">Oczekiwany kierunek:</span>
                          <span className={`text-sm ${d.prediction.expected_direction === 'bullish' ? 'text-green-400' : d.prediction.expected_direction === 'bearish' ? 'text-red-400' : 'text-muted'}`}>
                            {DIRECTION_LABEL[d.prediction.expected_direction] || d.prediction.expected_direction}
                          </span>
                        </div>
                      )}
                      {d.prediction.expected_geometry?.required && (
                        <div>
                          <span className="text-xs font-semibold text-muted block mb-0.5">Wymagana geometria:</span>
                          <p className="text-sm text-muted">{d.prediction.expected_geometry.required}</p>
                        </div>
                      )}
                      {d.prediction.confirmation_threshold != null && (
                        <div className="flex justify-between mb-1">
                          <span className="text-muted">Próg potwierdzenia:</span>
                          <span className="text-sm">{d.prediction.confirmation_threshold}</span>
                        </div>
                      )}
                      {d.prediction.invalidation_level != null && (
                        <div className="flex justify-between mb-1">
                          <span className="text-muted">Poziom unieważnienia:</span>
                          <span className="text-sm text-red-400">{d.prediction.invalidation_level}</span>
                        </div>
                      )}
                    </div>
                  )}
                </div>
                <div className="mt-2 flex items-center gap-2">
                  <CandleSvg name={d.name} direction={d.direction} recognized={d.recognized} total={d.candle_count} />
                  <span className="text-xs text-muted ml-2">Diagram poglądowy formacji</span>
                </div>
              </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  });

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 mb-2">
        <span className="text-sm font-semibold">🕯️ Formacje świecowe</span>
        <span className="px-2 py-0.5 rounded text-xs border border-border text-muted bg-panel2">
          {symbol} · {timeframe}
        </span>
        <span className="ml-auto text-xs text-muted">{families.length} rodzin</span>
      </div>
      <div className="space-y-2">
        {familyRows}
      </div>
    </div>
  );
}
