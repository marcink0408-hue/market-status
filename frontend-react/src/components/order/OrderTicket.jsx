import { useState, useCallback } from 'react';
import { lotsForRisk, riskAtMinLot, riskPctAtMinLot } from '../../utils/lot.js';
import { formatPrice, formatPLN, formatPct, formatLots } from '../../utils/format.js';
import { DECIMALS, PIP_SIZE, formatSymbolName } from '../../config.js';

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
  return v == null ? '—' : formatPrice(v, decimals);
}

export default function OrderTicket({
  instrument,
  capital,
  riskPct,
  onSetCapital,
  onSetRiskPct,
  onEnterOrder,
  onMarkSubmitted,
  xStationUrl,
}) {
  const ticket = instrument.order_ticket;
  const lotInfo = instrument.lot_info || {};
  const [copied, setCopied] = useState(null);

  if (!ticket) return null;

  const symbolKey = String(instrument.symbol).toLowerCase();
  const decimals = DECIMALS[symbolKey] != null ? DECIMALS[symbolKey] : 2;
  const sideLabel = ticket.side === 'BUY' ? 'Kupno (BUY)' : 'Sprzedaż (SELL)';
  const signalBarDate = instrument.signal?.signal_bar_date;
  const sessionLabel = signalBarDate
    ? String(signalBarDate).slice(0, 10).split('-').reverse().join('.')
    : '—';

  const slDistance = ticket.sl_distance;
  const tpDistance = ticket.tp_distance;
  const valuePerPoint = lotInfo.value_per_point;
  const fx = lotInfo.fx_to_account;
  const minLot = lotInfo.min_lot;
  const lotStep = lotInfo.lot_step;

  const riskAmount = capital * (riskPct / 100);
  const { lots, reason } = lotsForRisk({
    riskAmountAccount: riskAmount,
    stopDistancePrice: slDistance,
    valuePerPoint,
    fxToAccount: fx,
    minLot,
    lotStep,
  });

  const slRiskPln =
    lots > 0 && fx != null && valuePerPoint != null
      ? lots * slDistance * valuePerPoint * fx
      : null;
  const tpProfitPln =
    lots > 0 && fx != null && valuePerPoint != null
      ? lots * tpDistance * valuePerPoint * fx
      : null;
  const riskAtMin = riskAtMinLot({
    minLot,
    stopDistancePrice: slDistance,
    valuePerPoint,
    fxToAccount: fx,
  });
  const riskAtMinPct = riskPctAtMinLot({ riskPln: riskAtMin, capital });
  const rr = ticket.rr != null ? ticket.rr : slDistance > 0 ? tpDistance / slDistance : null;

  const showZeroHint = lots === 0 && reason === 'PONIZEJ_MIN_LOT';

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
        {done ? '✓ SKOPIOWANO' : 'Kopiuj'}
      </button>
    );
  };

  return (
    <section className="order-ticket">
      <div className="ticket-header">
        <span className="ticket-symbol">
          {formatSymbolName(instrument.xtb_symbol || instrument.symbol)}
        </span>
        <span className="ticket-source">XTB · xStation</span>
      </div>

      <div className="ticket-tab">Zlecenie Stop / Limit</div>

      <div className="ticket-field">
        <label className="field-label">Kierunek</label>
        <div className="field-value">{sideLabel}</div>
      </div>

      <div className="ticket-field">
        <label className="field-label">Wolumen (loty)</label>
        <div className="field-value-row">
          <span className="field-value">{lots === 0 ? '0' : formatLots(lots)}</span>
          {copyBtn(lots === 0 ? '0' : formatLots(lots))}
        </div>
        {showZeroHint && riskAtMin != null && (
          <p className="hint hint-warning">
            Poniżej minimalnego wolumenu ({minLot} lot). Wyświetlono 0 — ryzyko przy minimalnym locie:
            {formatPLN(riskAtMin)} ({formatPct(riskAtMinPct)} kapitału).
          </p>
        )}
        {!showZeroHint && reason && reason !== 'OK' && (
          <p className="hint hint-warning">
            Nie można obliczyć wolumenu: {reason}.
          </p>
        )}
      </div>

      <div className="ticket-field">
        <label className="field-label">Cena (wejście)</label>
        <div className="field-value-row">
          <span className="field-value">{fieldValue(ticket, 'entry', decimals)}</span>
          {copyBtn(fieldValue(ticket, 'entry', decimals))}
        </div>
      </div>

      <div className="ticket-field ticket-sl">
        <label className="field-label">Stop Loss</label>
        <div className="field-value-row">
          <span className="field-value">{fieldValue(ticket, 'sl', decimals)}</span>
          {copyBtn(fieldValue(ticket, 'sl', decimals))}
        </div>
        <div className="controls">
          <span className="control">
            <span className="control-label">PIPS</span>
            <span className="control-value">
              {ticket.sl_pips != null ? Math.round(ticket.sl_pips * 100) / 100 : '—'}
            </span>
            {copyBtn(ticket.sl_pips != null ? String(Math.round(ticket.sl_pips * 100) / 100) : '—')}
          </span>
          <span className="control">
            <span className="control-label">PLN</span>
            <span className="control-value">{slRiskPln != null ? formatPLN(slRiskPln) : '—'}</span>
            {copyBtn(slRiskPln != null ? formatPLN(slRiskPln) : '—')}
          </span>
        </div>
      </div>

      <div className="ticket-field ticket-tp">
        <label className="field-label">Take Profit</label>
        <div className="field-value-row">
          <span className="field-value">{fieldValue(ticket, 'tp', decimals)}</span>
          {copyBtn(fieldValue(ticket, 'tp', decimals))}
        </div>
        <div className="controls">
          <span className="control">
            <span className="control-label">PIPS</span>
            <span className="control-value">
              {ticket.tp_pips != null ? Math.round(ticket.tp_pips * 100) / 100 : '—'}
            </span>
            {copyBtn(ticket.tp_pips != null ? String(Math.round(ticket.tp_pips * 100) / 100) : '—')}
          </span>
          <span className="control">
            <span className="control-label">PLN</span>
            <span className="control-value">{tpProfitPln != null ? formatPLN(tpProfitPln) : '—'}</span>
            {copyBtn(tpProfitPln != null ? formatPLN(tpProfitPln) : '—')}
          </span>
        </div>
      </div>

      <div className="ticket-field">
        <label className="field-label">Ważność zlecenia</label>
        <div className="field-value-row">
          <span className="field-value">
            {ticket.expiry_date} {ticket.expiry_time}
          </span>
          {copyBtn(`${ticket.expiry_date} ${ticket.expiry_time}`)}
        </div>
      </div>

      <div className="ticket-summary">
        <span>
          Ryzyko przy minimalnym locie: <b>
            {riskAtMin != null ? formatPLN(riskAtMin) : '—'}
          </b>{' '}
          ({riskAtMinPct != null ? formatPct(riskAtMinPct) : '—'} kapitału)
        </span>
        <span>RR: <b>{rr != null ? rr.toFixed(2) : '—'}</b></span>
      </div>

      {signalBarDate && (
        <div className="ticket-warnings">
          <p className="ticket-warning">
            Przed złożeniem porównaj cenę wejścia z aktualnym kwotowaniem w xStation. Jeśli rynek jest
            już poniżej wejścia (Sell Stop) lub powyżej (Buy Stop), zlecenie wykona się od razu lub
            zostanie odrzucone.
          </p>
          <p className="ticket-warning">
            Poziomy wyliczono z danych Yahoo (orientacyjnych) z zamknięcia sesji {sessionLabel}.
          </p>
        </div>
      )}

      <p className="fine">
        Wpisz powyższe wartości w xStation. PIPS i PLN to wartości kontrolne — xStation pokaże je po
        wpisaniu ceny; porównaj je z tym panelem. Strona nie posiada dostępu do konta XTB i nie
        składa zlecenia.
      </p>

      <button type="button" className="btn-enter" onClick={onEnterOrder} disabled={!xStationUrl}>
        WEJDŹ W POZYCJĘ
      </button>

      <button type="button" className="btn-submitted" onClick={onMarkSubmitted}>
        Złożyłem zlecenie
      </button>
    </section>
  );
}
