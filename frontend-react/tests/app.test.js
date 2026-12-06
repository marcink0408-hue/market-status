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
  const utils = render(
    React.createElement(MainWorkspace, {
      instruments,
      activeSymbol,
      charts: {},
      history: {},
      loadChart,
    }),
  );
  return { ...utils, loadChart };
}

describe('MainWorkspace z danymi demo (public/demo/state.json)', () => {
  it('renderuje bez wyjątku — brak TDZ: instrument jest zadeklarowany przed useEffect', () => {
    const { container } = renderWorkspace();
    expect(container).toBeInTheDocument();
  });

  it('wyswietla panel INSTRUMENTY i symbole z demola', () => {
    renderWorkspace();
    expect(screen.getByText('INSTRUMENTY')).toBeInTheDocument();
    expect(screen.getByText(/US500/)).toBeInTheDocument();
    expect(screen.getByText(/EUR\/USD/)).toBeInTheDocument();
  });

  it('laduje wykres dla aktywnego symbolu z demola', () => {
    const { loadChart } = renderWorkspace('us500');
    expect(loadChart).toHaveBeenCalledWith('US500');
  });
});