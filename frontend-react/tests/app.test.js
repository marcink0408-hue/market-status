import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import * as fs from 'fs';
import * as path from 'node:path';
import React from 'react';
import MainWorkspace from '../src/components/workspace/MainWorkspace.jsx';

const demoState = JSON.parse(
  fs.readFileSync(path.join(process.cwd(), 'public/demo/state.json'), 'utf-8'),
);

const instruments = demoState.instruments;

function renderWorkspace(activeSymbol = 'us500') {
  const loadChart = vi.fn();
  render(
    React.createElement(MainWorkspace, {
      instruments,
      activeSymbol,
      charts: {},
      chartLoading: {},
      chartError: {},
      loadChart,
    }),
  );
  return { loadChart };
}

describe('MainWorkspace (sekcja wykresu)', () => {
  it('renderuje sekcję wykresu bez wyjątku', () => {
    renderWorkspace();
    expect(screen.getByText(/Wykres — US500 \(D1\)/)).toBeInTheDocument();
  });

  it('nie renderuje zakładek ani zakładki Historia', () => {
    renderWorkspace();
    expect(screen.queryByText('Kafelki')).not.toBeInTheDocument();
    expect(screen.queryByText('Wykres')).not.toBeInTheDocument();
    expect(screen.queryByText('Historia')).not.toBeInTheDocument();
  });

  it('woła loadChart dla aktywnego symbolu (xtb_symbol)', () => {
    const { loadChart } = renderWorkspace('us500');
    expect(loadChart).toHaveBeenCalledWith('US500');
  });

  it('komunikat braku danych gdy brak świec', () => {
    renderWorkspace();
    expect(screen.getByText(/Brak danych wykresu/)).toBeInTheDocument();
  });
});
