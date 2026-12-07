import { useState, useCallback } from 'react';
import { formatPrice } from '../../utils/format.js';
import { DECIMALS, formatSymbolName } from '../../config.js';

function copyToClipboard(text) {
  if (text == null || text === '') return false;
  try {
    void navigator.clipboard.writeText(String(text));
    return true;
  } catch (e) {
    return false;
  }
}

function fieldValue(ticket, key, decimals) {
  const v = ticket[key];
  return v == null ? '\u2014' : formatPrice(v, decimals);
}

export default function OrderTicket({
  instrument,
  onEnterOrder,
  onMarkSubmitted,
  xStationUrl,
}) {
  const ticket = instrument.order_ticket;

  if (!ticket) return null;

  const symbolKey = String(instrument.symbol).toLowerCase();
  const decimals = DECIMALS[symbolKey] != null ? DECIMALS[symbolKey] : 2;
  const sideLabel = ticket.side === 'BUY' ? 'Kupno (BUY)' : 'Sprzeda\u017a (SELL)';
  const orderTypeLabel = ticket.side === 'BUY' ? 'Buy Stop' : 'Sell Stop';
  const signalBarDate = instrument.signal?.signal_bar_date;
  const sessionLabel = signalBarDate
    ? String(signalBarDate).slice(0, 10).split('-').reverse().join('.')
    : '\u2014';

  const [copied, setCopied] = useState(null);

  const handleCopy = useCallback((value) => {
    const ok = copyToClipboard(value);
    setCopied(value);
    setTimeout(() => setCopied(null), 1200);
  }, []);

  const copyBtn = (value) => {
    const done = copied === value;
    return (
      <button
        type="button"
        className="copy-btn"
        onClick={() => handleCopy(value)}
        title="Skopiuj do schowka"
        aria-label={done ? 'Skopiowano' : 'Kopiuj'}
      >
        {done ? '\u2713 SKOPIOWANO' : 'Kopiuj'}
      </button>
    );
  };

  return (
    <section className="order-ticket">
      <div className="ticket-header">
        <span className="ticket-symbol">
          {formatSymbolName(instrument.xtb_symbol || instrument.symbol)}
        </span>
        <span className="ticket-source">XTB \u00b7 xStation</span>
      </div>

      <div className="ticket-tab">Zlecenie Oczekuj\u0105ce (Stop / Limit)</div>

      <div className="ticket-field">
        <label className="field-label">Instrument</label>
        <div className="field-value-row">
          <span className="field-value">{instrument.xtb_symbol || instrument.symbol}</span>
          {copyBtn(instrument.xtb_symbol || instrument.symbol)}
        </div>
      </div>

      <div className="ticket-field">
        <label className="field-label">Kierunek / typ zlecenia</label>
        <div className="field-value-row">
          <span className="field-value">{sideLabel} \u2014 {orderTypeLabel}</span>
        </div>
      </div>

      <div className="ticket-field">
        <label className="field-label">Cena wej\u015bcia (Entry)</label>
        <div className="field-value-row">
          <span className="field-value">{fieldValue(ticket, 'entry', decimals)}</span>
          {copyBtn(fieldValue(ticket, 'entry', decimals))}
        </div>
      </div>

      <div className="ticket-field ticket-sl">
        <label className="field-label">Stop Loss (SL)</label>
        <div className="field-value-row">
          <span className="field-value">{fieldValue(ticket, 'sl', decimals)}</span>
          {copyBtn(fieldValue(ticket, 'sl', decimals))}
        </div>
      </div>

      <div className="ticket-field ticket-tp">
        <label className="field-label">Take Profit (TP)</label>
        <div className="field-value-row">
          <span className="field-value">{fieldValue(ticket, 'tp', decimals)}</span>
          {copyBtn(fieldValue(ticket, 'tp', decimals))}
        </div>
      </div>

      <div className="ticket-field">
        <label className="field-label">Wa\u017cno\u015b\u0107 zlecenia</label>
        <div className="field-value-row">
          <span className="field-value">
            {ticket.expiry_date} {ticket.expiry_time}
          </span>
          {copyBtn(`${ticket.expiry_date} ${ticket.expiry_time}`)}</div>
      </div>

      <p className="fine">
        Dane Yahoo, zamkni\u0119cie sesji {sessionLabel}. Strona nie sk\u0142ada zlece\u0144 — wpisz warto\u015bci
        r\u0119cznie w xStation.
      </p>

      <button type="button" className="btn-enter" onClick={onEnterOrder} disabled={!xStationUrl}>
        WEJD\u0178 W POZYCJ\u0118
      </button>

      <button type="button" className="btn-submitted" onClick={onMarkSubmitted}>
        Z\u0142o\u017cy\u0142em zlecenie
      </button>
    </section>
  );
}