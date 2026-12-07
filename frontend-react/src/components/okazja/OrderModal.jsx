import OrderPanel from '../order/OrderTicket.jsx';

export default function OrderModal({ instrument, onClose }) {
  if (!instrument) return null;
  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label="Panel zlecenia" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <OrderPanel instrument={instrument} onClose={onClose} />
      </div>
    </div>
  );
}
