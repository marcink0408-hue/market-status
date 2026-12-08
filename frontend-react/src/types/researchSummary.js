/* Typy i etykiety dla osobnego kontraktu publikacyjnego RESEARCH.
 * Frontend nie oblicza metryk — tylko interpretuje i prezentuje podsumowanie
 * dostarczone przez backend (plik research_summary.json).
 */

export const RESEARCH_SCHEMA_VERSION = '1.0.0';

// Klasy jakości dowodów (z backendu EvidenceQualityClass — bez zmian).
export const EVIDENCE_CLASS = {
  INSUFFICIENT_DATA: 'INSUFFICIENT_DATA',
  RESEARCH_REQUIRED: 'RESEARCH_REQUIRED',
  UNSTABLE: 'UNSTABLE',
  PROMISING: 'PROMISING',
  ROBUST: 'ROBUST',
  REJECTED: 'REJECTED',
};

export const EVIDENCE_LABELS = {
  [EVIDENCE_CLASS.INSUFFICIENT_DATA]: {
    label: 'Niewystarczające dane',
    desc: 'Za mało wyników lub danych do oceny strategii.',
    class: 'ev-insufficient',
  },
  [EVIDENCE_CLASS.RESEARCH_REQUIRED]: {
    label: 'Wymagane dalsze badania',
    desc: 'Brak wystarczających dowodów — konieczna walidacja out-of-sample.',
    class: 'ev-research-required',
  },
  [EVIDENCE_CLASS.UNSTABLE]: {
    label: 'Niestabilne',
    desc: 'Wyniki rozbieżne między okresami lub wysoka czułość na parametry.',
    class: 'ev-unstable',
  },
  [EVIDENCE_CLASS.PROMISING]: {
    label: 'Obiecujące',
    desc: 'Wynik dodatni i potwierdzone OOS, ale nie wszystkie warunki ROBUST spełnione. Nie oznacza gotowości do handlu.',
    class: 'ev-promising',
  },
  [EVIDENCE_CLASS.ROBUST]: {
    label: 'Odporne (ROBUST)',
    desc: 'Wynik dodatni, stabilny, potwierdzone OOS, duża próba, niskie overfitting.',
    class: 'ev-robust',
  },
  [EVIDENCE_CLASS.REJECTED]: {
    label: 'Odrzucone',
    desc: 'Wynik ujemny lub wysokie ryzyko overfittingu — hipoteza falsyfikowana.',
    class: 'ev-rejected',
  },
};

// Kategorie błędów adaptera RESEARCH (komunikaty dla użytkownika).
export const RESEARCH_ERROR = {
  FILE_NOT_FOUND: 'FILE_NOT_FOUND',
  INVALID_JSON: 'INVALID_JSON',
  UNKNOWN_SCHEMA_VERSION: 'UNKNOWN_SCHEMA_VERSION',
  INVALID_SCHEMA: 'INVALID_SCHEMA',
  STALE_REPORT: 'STALE_REPORT',
};

export const RESEARCH_ERROR_MESSAGES = {
  [RESEARCH_ERROR.FILE_NOT_FOUND]: 'Nie wykonano jeszcze badania RESEARCH — brak raportu podsumowującego.',
  [RESEARCH_ERROR.INVALID_JSON]: 'Plik podsumowania RESEARCH jest uszkodzony i nie można go odczytać.',
  [RESEARCH_ERROR.UNKNOWN_SCHEMA_VERSION]: (v, expected) =>
    `Nieobsługiwana wersja schematu RESEARCH: ${v} (oczekiwano ${expected}).`,
  [RESEARCH_ERROR.INVALID_SCHEMA]: 'Kontrakt RESEARCH nie przeszedł walidacji.',
  [RESEARCH_ERROR.STALE_REPORT]: 'Raport RESEARCH jest nieaktualny.',
};
