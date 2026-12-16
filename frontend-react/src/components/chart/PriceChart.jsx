import { useMemo } from 'react';

export default function PriceChart({ chart, signal, loading, error, symbol, timeframe = 'D1', dataReliable = true }) {
  // Wykresy zostały całkowicie usunięte z interfejsu zgodnie z wymaganiami.
  // Aplikacja koncentruje się wyłącznie na tablicy sygnałów.
  return (
    <div style={{ padding: 24px, textAlign: 'center', color: '#8a8a8a', background: '#0e0d0d' }}>
      <p>Wykresy zostały usunięte z interfejsu.</p>
      <p style={{ fontSize: 0.85rem }}>Aplikacja koncentruje się na tablicy sygnałów wszystkich instrumentów.</p>
    </div>
  );
}
