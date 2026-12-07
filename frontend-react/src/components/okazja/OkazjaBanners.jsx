import { computeOpportunities } from '../../utils/opportunities.js';
import OkazjaBanner from './OkazjaBanner.jsx';

/**
 * OkazjaBanners renderuje listę okazji z jednej listy źródła prawdy.
 * - Gdy przekazano `opportunities` (z state.opportunities) — używa ich bezpośrednio.
 * - Gdy brak (dane demo, stare dane) — oblicza listę tą samą regułą z `instruments`.
 * Kolejność: KANDYDAT przed OBSERWACJA, w obrębie grupy alfabetycznie po symbolu.
 */
export default function OkazjaBanners({ instruments, opportunities: opportunitiesProp, onEnter }) {
  const opportunities = opportunitiesProp || computeOpportunities(instruments);

  if (opportunities.length === 0) return null;

  return (
    <div className="okazja-banners" role="alert" aria-live="polite">
      {opportunities.map((opp) => {
        const instrument = instruments.find((i) => String(i.symbol).toLowerCase() === String(opp.instrument).toLowerCase()) || opp;
        return (
          <div key={opp.instrument} className="okazja-banner">
            <OkazjaBanner instrument={instrument} onEnter={onEnter} />
          </div>
        );
      })}
    </div>
  );
}
