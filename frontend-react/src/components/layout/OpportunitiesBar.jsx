import { useMemo } from 'react';
import { INSTRUMENT_ORDER } from '../../config.js';

const STAGE_LABELS = {
  3: 'PEŁNY SYGNAŁ',
  2: 'POTWIERDZENIE',
};

export default function OpportunitiesBar({ instruments, timeframe, INSTRUMENT_ORDER }) {
  const opportunities = useMemo(() => {
    const list = [];
    for (const inst of instruments) {
      const tf = inst.getTimeframe(timeframe);
      if (!tf || !tf.long || !tf.short) continue;

      const longGreen = tf.long.lamps.filter(l => l.status === 'GREEN').length;
      const shortGreen = tf.short.lamps.filter(l => l.status === 'GREEN').length;

      if (longGreen >= 2) {
        list.push({
          symbol: inst.symbol,
          name: inst.name,
          direction: 'LONG',
          stage: longGreen,
        });
      }
      if (shortGreen >= 2) {
        list.push({
          symbol: inst.symbol,
          name: inst.name,
          direction: 'SHORT',
          stage: shortGreen,
        });
      }
    }
    // 3/3 before 2/3, then by stage descending
    list.sort((a, b) => b.stage - a.stage);
    return list;
  }, [instruments, timeframe]);

  if (opportunities.length === 0) return null;

  return (
    <section className="rp-okazja">
      <div className="rp-okazja-inner">
        <span className="rp-okazja-dot" aria-hidden="true">●</span>
        <span className="rp-okazja-label">OKAZJE — etapy 2/3 i 3/3 na interwale {timeframe}</span>
        <div className="rp-okazja-list">
          {opportunities.map((opp, i) => (
            <div key={i} className="rp-okazja-item">
              <span className="rp-okazja-name">{opp.name}</span>
              <span className={`rp-okazja-dir ${opp.direction === 'LONG' ? 'rp-dir-long' : 'rp-dir-short'}`}>
                {opp.direction}
              </span>
              <span className="rp-okazja-stage">Etap {opp.stage}/3</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}