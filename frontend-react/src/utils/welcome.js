/** Logika ekranu powitalnego: czy pominąć WelcomeScreen i jakie podsumowanie pokazać. */

export function signalKey(instrument) {
  if (!instrument || !instrument.signal) return null;
  return `${instrument.symbol}+${instrument.signal.signal_bar_date}`;
}

/* Czy istnieje nieozłożony sygnał READY (użytkownik nie kliknął „Złożyłem zlecenie”). */
export function hasReadyUnsubmitted(instruments, submitted = {}) {
  return instruments.some(
    (i) => i.status === 'READY' && i.signal && !submitted[signalKey(i)]
  );
}

/* Pierwszy instrument z nieozłożonym sygnałem READY (okazja do pokazania w banerze/modalu). */
export function pendingInstrument(instruments, submitted = {}) {
  return instruments.find(
    (i) => i.status === 'READY' && i.signal && !submitted[signalKey(i)]
  );
}

/*
 * Podsumowanie na ekranie powitalnym gdy nie ma okazji:
 * "Dane z <data>. Brak okazji dziś" lub "Dane z <data>. Obserwowane: UK100, EURUSD".
 * Zwraca null gdy jest sygnał READY (wtedy powitanie jest pomijane).
 */
export function welcomeSummary(instruments, lastBarDate) {
  const ready = instruments.filter((i) => i.status === 'READY' && i.signal);
  if (ready.length > 0) return null;
  const watch = instruments.filter((i) => i.status === 'WATCH');
  const datePart = lastBarDate ? `Dane z ${lastBarDate}. ` : '';
  if (watch.length > 0) {
    return `${datePart}Obserwowane: ${watch.map((i) => i.symbol.toUpperCase()).join(', ')}`;
  }
  return `${datePart}Brak okazji dziś`;
}
