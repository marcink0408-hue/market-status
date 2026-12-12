import { useEffect, useRef } from 'react';

/**
 * Lampka etapu ICHI_ST w stylu świateł startowych F1.
 * - active: świeci pełnym kolorem kierunku z poświatą (box-shadow glow)
 * - inactive: ciemna z delikatnym obrysem
 * - invalidated: gasnie na szaro/bursztynowo
 * - Animacja zaświecenia sekwencyjna (opóźnienie ~250ms między lampkami)
 * - prefers-reduced-motion: wyłącza animacje
 */
export default function StageLight({ stage, active, direction, invalidated, waitPullback, index, delayMs = 0, extraClass = '' }) {
  const ref = useRef(null);
  const reducedMotion = typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Kolor kierunku
  const directionColor = direction === 'LONG' ? '#45e18c' : direction === 'SHORT' ? '#ff5147' : '#aaa4a4';
  // Kolor lampki gdy nieaktywna / zgaszona
  const inactiveColor = invalidated ? '#8a5a1a' : '#2a2323';

  // Czy lampka powinna świecić
  const isLit = active && !invalidated && !waitPullback;

  useEffect(() => {
    if (reducedMotion || !ref.current) return;
    if (!isLit) return;
    // Animacja fade-in z opóźnieniem
    const el = ref.current;
    el.style.opacity = '0';
    el.style.transition = `opacity ${delayMs}ms ease, box-shadow 300ms ease`;
    const timer = setTimeout(() => {
      el.style.opacity = '1';
    }, delayMs);
    return () => clearTimeout(timer);
  }, [isLit, delayMs, reducedMotion]);

  const classes = [
    'ichi-stage-light',
    isLit ? 'ichi-stage-light--lit' : 'ichi-stage-light--off',
    invalidated ? 'ichi-stage-light--invalidated' : '',
    waitPullback ? 'ichi-stage-light--wait' : '',
    extraClass,
  ].filter(Boolean).join(' ');

  const style = {
    '--light-color': directionColor,
  };

  return (
    <div className={classes} style={style} ref={ref} title={`Etap ${stage}`} aria-label={`Etap ${stage}, ${isLit ? 'aktywny' : 'nieaktywny'}`}>
      <div className="ichi-stage-light__glow" aria-hidden="true" />
    </div>
  );
}