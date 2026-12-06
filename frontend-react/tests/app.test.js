import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import App from '../src/App.jsx';
import * as fs from 'fs';

const demoState = JSON.parse(
  fs.readFileSync(new URL('../public/demo/state.json', import.meta.url), 'utf-8'),
);

function mockFetch(data, ok = true) {
  const response = new Response(JSON.stringify(data), {
    status: ok ? 200 : 500,
    headers: { 'content-type': 'application/json' },
  });
  return vi.spyOn(globalThis, 'fetch').mockImplementation(() => Promise.resolve(response));
}

let fetchSpy;

beforeEach(() => {
  fetchSpy = mockFetch(demoState, true);
});

afterEach(() => {
  if (fetchSpy) fetchSpy.mockRestore();
});

describe('App w trybie demo (?demo=1)', () => {
  it('renderuje aplikację bez wyjątku; widoczny tekst "OKAZJA" i przycisk "WEJDŹ W POZYCJĘ"', async () => {
    render(<App />);
    await waitFor(() => screen.getByText(/OKAZJA/));
    expect(screen.getByText(/WEJDŹ W POZYCJĘ/)).toBeInTheDocument();
  });

  it('fetch zwraca błąd -> komunikat "Brak danych", nie wyjątek', async () => {
    fetchSpy.mockRestore();
    fetchSpy = mockFetch(null, false);
    render(<App />);
    await waitFor(() => screen.getByText(/Brak danych/));
  });
});