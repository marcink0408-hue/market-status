import { formatPrice } from '../../utils/format.js';
import { formatSymbolName } from '../../config.js';

export default function OrderPanel({ instrument, onClose }) {
  const ticket = instrument.order_ticket;
  if (!ticket) return null;

  const symbolKey = String(instrument.symbol).toLowerCase();
  const name = formatSymbolName(instrument.xtb_symbol || instrument.symbol);
  const sidePl = ticket.side === 'BUY' ? 'Kupno (BUY)' : 'Sprzedaż (SELL)';

  return (
    <section className="order-panel" role="dialog" aria-modal="true" aria-label="Panel zlecenia">
      <div className="order-panel-header">
        <h2>Panel zlecenia — {name}</h2>
        <button type="button" className="order-panel-close" onClick={onClose} aria-label="Zamknij">
          ✕
        </button>
      </div>
      <div className="order-panel-body">
        <div className="order-row">
          <span className="order-label">Kierunek</span>
          <span className="order-value">{sidePl}</span>
        </div>
        <div className="order-row">
          <span className="order-label">Cena wejścia</span>
          <span className="order-value">{formatPrice(symbolKey, ticket.entry, 'order')}</span>
        </div>
        <div className="order-row ticket-sl">
          <span className="order-label">Stop Loss (SL)</span>
          <span className="order-value">{formatPrice(symbolKey, ticket.sl, 'order')}</span>
        </div>
        <div className="order-row ticket-tp">
          <span className="order-label">Take Profit (TP)</span>
          <span className="order-value">{formatPrice(symbolKey, ticket.tp, 'order')}</span>
        </div>
        <div className="order-row">
          <span className="order-label">DATA</span>
          <span className="order-value">{ticket.expiry_date} {ticket.expiry_time}</span>
        </div>
      </div>
    </section>
  );
}
