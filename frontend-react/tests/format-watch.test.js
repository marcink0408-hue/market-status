import { describe, it, expect } from 'vitest';
import { formatWatchText } from '../src/utils/format.js';

describe('formatWatchText — warianty opisu WATCH ze state.json', () => {
  it('eurusd: wybicie Donchiana dolnego, 4 miejsca, nawias usunięty', () => {
    const src = 'Obserwuj wybicie Donchiana dolnego ok. 1.0792 (odległość 0.01 <= 1.5 ATR)';
    const out = formatWatchText('eurusd', src);
    expect(out).toBe('Obserwuj wybicie Donchiana dolnego ok. 1,0792');
    expect(out).not.toContain('(odległość');
    // nie powstają dodatkowe cyfry (np. 0,0100 zamiast usuniętego 0.01)
  });

  it('usdjpy: pullback do EMA20, 2 miejsca, nawias usunięty', () => {
    const src = 'Obserwuj pullback do EMA20 ok. 159.5766 (odległość 0.76 <= 1.0 ATR)';
    const out = formatWatchText('usdjpy', src);
    expect(out).toBe('Obserwuj pullback do EMA20 ok. 159,58');
    expect(out).not.toContain('(odległość');
  });

  it('nie zawiera podwójnie sformatowanych cyfr ani 잔ymkowań źródłowych', () => {
    const cases = [
      ['eurusd', 'Obserwuj wybicie Donchiana górnego ok. 1.0850 (odległość 0.02 <= 1.5 ATR)'],
      ['usdjpy', 'Obserwuj pullback do EMA20 ok. 160.4000 (odległość 0.05 <= 1.0 ATR)'],
    ];
    for (const [symbol, src] of cases) {
      const out = formatWatchText(symbol, src);
      // nawias z odległością musi zniknąć w całości
      expect(out).not.toContain('(odległość');
      expect(out).not.toMatch(/odległość/);
      // każda pozostała liczba to liczba z źródła zaokrąglona (maks 4 miejsca, eurusd; 2 reszta)
      const maxDecimals = symbol === 'eurusd' ? 4 : 2;
      for (const match of out.matchAll(/\d+,\d+/g)) {
        expect(match[0].split(',')[1].length).toBeLessThanOrEqual(maxDecimals);
      }
      // nie powstają dodatkowe cyfry (np. "0,0100" zamiast usuniętego "0.01")
      expect(out).not.toMatch(/0,0{3,}\b/);
    }
  });

  it('null zwraca null', () => {
    expect(formatWatchText('eurusd', null)).toBeNull();
  });
});
