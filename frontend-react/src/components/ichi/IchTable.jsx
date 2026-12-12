import { useState, useEffect, useMemo } from 'react';
import StageLight from './StageLight.jsx';
import { formatPrice } from '../../utils/format.js';
import { SYMBOL_DISPLAY_NAMES } from '../../config.js';

const INSTRUMENT_ORDER = ['usdjpy', 'eurusd', 'gold', 'uk100', 'us500'];

const DIRECTION_LABELS = {
  LONG: { label: 'KUPNO ▲', color: '#45e18c', textColor: '#000' },
  SHORT: { label: 'SPRZEDAŻ ▼', color: '#ff5147', textColor: '#000' },
  NONE: { label: 'BRAK SYGNAŁU', color: '#aaa4a4', textColor: '#fff' },
};

const STAGE_LABELS = { 1: 'OBSERWACJA', 2: 'OSTRZEŻENIE 1', 3: 'OSTRZEŻENIE 2', 4: 'WEJŚCIE' };

export default function IchTable({ instruments, onSelect, activeSymbol }) {
  const [lightsOn, setLightsOn] = useState(false);

  useEffect(() => {
    const reducedMotion =
      typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion) { setLightsOn(true); return; }
    const timer = setTimeout(() => setLightsOn(true), 100);
    return () => clearTimeout(timer);
  }, []);

  const rows = useMemo(() => {
    return INSTRUMENT_ORDER.map((symbol) => {
      const instr = instruments.find((i) => String(i.symbol).toLowerCase() === symbol) || null;
      const ichi = instr?.ichi || {};
      const direction = ichi.direction || 'NONE';
      const stage = Number(ichi.stage) || 0;
      const dirInfo = DIRECTION_LABELS[direction] || DIRECTION_LABELS.NONE;
      const invalidated = Boolean(ichi.invalidated);
      const waitPullback = Boolean(ichi.wait_pullback);
      const order = ichi.order || null;
      const barsInCycle = Number(ichi.bars_in_cycle) || 0;
      return {
        symbol, name: SYMBOL_DISPLAY_NAMES[symbol] || symbol.toUpperCase(),
        direction, stage,
        stageName: ichi.stage_name || STAGE_LABELS[stage] || 'NEUTRAL',
        dirInfo, invalidated, waitPullback, order, barsInCycle,
        conditions: ichi.conditions || [], price: instr?.price,
      };
    });
  }, [instruments]);

  const isActive = (symbol) => String(activeSymbol).toLowerCase() === symbol;

  return (
    <section className="ichi-section" aria-labelledby="ichi-heading">
      <div className="ichi-header">
        <h2 id="ichi-heading" className="ichi-title">ICHI · Ichimoku + SuperTrend</h2>
        <span className="ichi-live-badge" aria-live="polite">
          {lightsOn ? 'SYGNAŁY AKTYWNE' : '—'}
        </span>
      </div>
      <div className="ichi-table-wrap">
        <table className="ichi-table" role="grid" aria-label="Tabela etapów ICHI_ST">
          <thead>
            <tr>
              <th scope="col" className="th-name">Instrument</th>
              <th scope="col" className="th-direction">Kierunek</th>
              <th scope="col" className="th-stage">Etapy</th>
              <th scope="col" className="th-status">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const selected = isActive(row.symbol);
              const litStages = row.invalidated || row.waitPullback
                ? [] : Array.from({ length: row.stage }, (_, i) => i + 1);
              return (
                <tr
                  key={row.symbol}
                  className={`ichi-row ${selected ? 'ichi-row--active' : ''} ${row.invalidated ? 'ichi-row--invalidated' : ''} ${row.waitPullback ? 'ichi-row--wait' : ''}`}
                  role="row" onClick={() => onSelect?.(row.symbol)} aria-selected={selected}
                >
                  <td className="td-name">
                    <span className="name">{row.name}</span>
                    {row.price != null && <span className="name-price">{formatPrice(row.symbol, row.price)}</span>}
                  </td>
                  <td className="td-direction">
                    <span
                      className={`direction-chip direction-${row.direction.toLowerCase()}`}
                      style={{ backgroundColor: row.dirInfo.color, color: row.dirInfo.textColor }}
                    >
                      {row.dirInfo.label}
                    </span>
                  </td>
                  <td className="td-stage">
                    <div className="lights-row" role="row" aria-label={`Lampki ${row.name}`}>
                      {[1, 2, 3, 4].map((s) => {
                        const active = litStages.includes(s);
                        const delay = lightsOn ? (s - 1) * 250 : 0;
                        const go = row.stage === 4 && s === 4 ? 'ichi-stage-light--go' : '';
                        return (
                          <StageLight key={s} stage={s} active={active} direction={row.direction}
                            invalidated={row.invalidated} waitPullback={row.waitPullback}
                            index={s} delayMs={delay} extraClass={go} />
                        );
                      })}
                    </div>
                    <div className="lights-labels">
                      {[1, 2, 3, 4].map((s) => (
                        <span key={s} className="light-label">{STAGE_LABELS[s]}</span>
                      ))}
                    </div>
                    {row.invalidated && <span className="stage-tag stage-tag--invalidated">UNIEWAŻNIONE</span>}
                    {row.waitPullback && !row.invalidated && <span className="stage-tag stage-tag--wait">CZEKAJ NA KOREKTĘ</span>}
                    {row.stage === 4 && !row.invalidated && <span className="stage-tag stage-tag--entry">WEJŚCIE</span>}
                  </td>
                  <td className="td-status">
                    <span className="status-text">{row.stageName}</span>
                    {row.barsInCycle > 0 && <span className="bars-text">{row.barsInCycle} świec w cyklu</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}