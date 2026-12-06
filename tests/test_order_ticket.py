"""Testy kontraktu order_ticket w state.json (docs/CONTRACT.md)."""

from core.state import _build_order_ticket, update_state


def _signal(direction="LONG", entry=5500.123456, stop=5450.654321, target=5625.0):
    return {
        "type": "PULLBACK",
        "direction": direction,
        "entry": entry,
        "stop": stop,
        "target": target,
        "rr": 2.5,
        "valid_until": "2026-12-10T23:00:00",
        "signal_bar_date": "2026-12-07T00:00:00",
        "reason": "powod testowy",
    }


def _res(symbol="us500", signal=None, xtb_symbol="US500"):
    return {
        "symbol": symbol,
        "xtb_symbol": xtb_symbol,
        "group": "INDEKSY",
        "signal": signal,
        "status": "READY" if signal else "NO_SETUP",
    }


def test_order_ticket_long_us500():
    sig = _signal()
    ticket = _build_order_ticket(_res("us500", sig), sig)
    assert ticket is not None
    assert ticket["xtb_symbol"] == "US500"
    assert ticket["tab"] == "STOP_LIMIT"
    assert ticket["side"] == "BUY"
    assert ticket["entry"] == 5500.12
    assert ticket["sl"] == 5450.65
    assert ticket["tp"] == 5625.0
    assert ticket["sl_distance"] == 49.47
    assert ticket["tp_distance"] == 124.88
    assert ticket["sl_pips"] == 49.47  # pip_size us500 = 1.0
    assert ticket["tp_pips"] == 124.88
    assert ticket["sl_pct"] == round(49.47 / 5500.12 * 100.0, 4)
    assert ticket["tp_pct"] == round(124.88 / 5500.12 * 100.0, 4)
    assert ticket["expiry_date"] == "2026-12-10"
    assert ticket["expiry_time"] == "23:00"
    assert ticket["setup"] == "PULLBACK"
    assert ticket["reason"] == "powod testowy"
    assert ticket["signal_bar_date"] == "2026-12-07T00:00:00"
    assert ticket["rr"] == 2.5


def test_order_ticket_short_eurusd_5_decimals():
    sig = _signal(direction="SHORT", entry=1.08523, stop=1.09023, target=1.07273)
    ticket = _build_order_ticket(_res("eurusd", sig, "EURUSD"), sig)
    assert ticket["side"] == "SELL"
    assert ticket["entry"] == 1.08523  # decimals eurusd = 5
    assert ticket["sl"] == 1.09023
    assert ticket["tp"] == 1.07273
    assert ticket["sl_pips"] == 50.0  # 0.005 / 0.0001
    assert ticket["tp_pips"] == 125.0


def test_order_ticket_entry_bierze_sie_z_signalu_nie_od_ceny_rynkowej():
    """order_ticket.entry/sl/tp musza byc rowne signal.entry/stop/target nawet gdy
    instr price (cena rynkowa) jest rozny od entry sygnalu."""
    sig = _signal(entry=5500.0, stop=5450.0, target=5625.0)
    res = _res("us500", sig)
    res["price"] = 5480.0  # cena rynkowa != entry sygnalu
    ticket = _build_order_ticket(res, sig)
    assert ticket is not None
    assert ticket["entry"] == sig["entry"]
    assert ticket["entry"] != res["price"]
    assert ticket["sl"] == sig["stop"]
    assert ticket["tp"] == sig["target"]
    assert ticket["side"] == "BUY"


def test_order_ticket_none_signal():
    assert _build_order_ticket(_res("us500"), None) is None


def test_update_state_includes_order_ticket():
    res = [_res("us500", _signal())]
    state = update_state({}, res, last_bar_date="2026-12-07", fx_rates={})
    instr = state["instruments"][0]
    assert state["last_bar_date"] == "2026-12-07"
    assert state["fx_rates"] == {}
    assert instr["order_ticket"] is not None
    assert instr["order_ticket"]["side"] == "BUY"


def test_update_state_no_signal_no_order_ticket():
    res = [_res("us500", None)]
    state = update_state({}, res)
    assert state["instruments"][0]["order_ticket"] is None
    assert state["instruments"][0]["status"] == "NO_SETUP"
