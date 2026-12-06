import OrderTicket from '../order/OrderTicket.jsx';

export default function OrderModal({
  instrument,
  capital,
  riskPct,
  onSetCapital,
  onSetRiskPct,
  onEnterOrder,
  onMarkSubmitted,
  onClose,
  xStationUrl,
}) {
  if (!instrument) return null;
  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label="Panel zlecenia">
      <div className="modal">
        <div className="modal-header">
          <h2>Panel zlecenia — {instrument.xtb_symbol || instrument.symbol}</h2>
          <button type="button" className="modal-close" onClick={onClose} aria-label="Zamknij">
            ✕
          </button>
        </div>
        <div className="modal-body">
          <OrderTicket
            instrument={instrument}
            capital={capital}
            riskPct={riskPct}
            onSetCapital={onSetCapital}
            onSetRiskPct={onSetRiskPct}
            onEnterOrder={onEnterOrder}
            onMarkSubmitted={onMarkSubmitted}
            xStationUrl={xStationUrl}
          />
        </div>
      </div>
    </div>
  );
}
