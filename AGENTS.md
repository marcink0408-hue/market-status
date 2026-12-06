# AGENTS.md — Market Status (skaner EOD D1)

Projekt: skaner End-of-Day D1 dla swing tradera XTB. 5 instrumentów: us500, uk100, eurusd, usdjpy, gold.
Core (`core/`) to czysta matematyka i detekcja setupów. `state.json` jest jedynym kontraktem danych.
Frontend tylko wyświetla dane; nie liczy kapitału. Reguły z `.clinerules`.

Gałąź robocza: `v3` (commity wyłącznie na v3, nigdy na main bez zgody).
Używane technologie: Python 3.12, yfinance, pandas, numpy, pytest.
Frontend: `frontend-react/` (React + Vite + Tailwind, bez zmian na tym etapie).
Dane: yfinance (D1), cache w `data_cache/` (gitignored), output w `output/` (gitignored).

Elementy nienaruszalne: `.clinerules`, `AGENTS.md`, `.gitignore`, `requirements.txt`, `Kalkulator_XTB.html`,
`frontend-react/`, `.github/workflows/`.