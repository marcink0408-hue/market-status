/**
 * Jedno źródło prawdy dla listy okazji (baner + Telegram + panel zlecenia).
 * Reguła identyczna w Pythonie (scripts/telegram_message.py) i w frontendzie.
 *
 * Okazja = instrument ze statusem READY i kompletnym order_ticket (entry, sl, tp).
 * Kolejność: KANDYDAT przed OBSERWACJA; w obrębie grupy alfabetycznie po symbolu.
 * Pola: instrument, kierunek, strategia, evidence_status, entry, sl, tp, ważność.
 */

export function opportunityDirectionPl(direction) {
  return direction === 'SHORT' ? 'SPRZEDAJ' : 'KUP';
}

export function computeOpportunities(instruments) {
  const list = [];
  for (const instr of (instruments || [])) {
    if (instr.status !== 'READY') continue;
    const ticket = instr.order_ticket;
    if (!ticket || ticket.entry == null || ticket.sl == null || ticket.tp == null) continue;
    const signal = instr.signal || {};
    const valid = ticket.expiry_date
      ? `${ticket.expiry_date} ${ticket.expiry_time || ''}`.trim()
      : signal.valid_until
        ? String(signal.valid_until).slice(0, 16)
        : '—';
    list.push({
      instrument: instr.symbol,
      xtb_symbol: instr.xtb_symbol || instr.symbol,
      group: instr.group,
      direction: signal.direction,
      strategia: signal.type,
      evidence_status: signal.evidence_status,
      entry: ticket.entry,
      sl: ticket.sl,
      tp: ticket.tp,
      ważność: valid,
    });
  }
  const rankEvidence = (e) => (e === 'KANDYDAT' ? 0 : e === 'OBSERWACJA' ? 1 : 2);
  list.sort(
    (a, b) =>
      rankEvidence(a.evidence_status) - rankEvidence(b.evidence_status) ||
      String(a.instrument).localeCompare(String(b.instrument))
  );
  return list;
}