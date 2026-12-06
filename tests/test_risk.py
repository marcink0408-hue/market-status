"""Testy core/risk.py — lots_for_risk i lot_info (bez sieci, bez kapitału uzytkownika)."""

from __future__ import annotations

from core.config import INSTRUMENTS
from core.risk import lot_info, lots_for_risk, fx_rate_to_account


def test_lots_for_risk_eurusd_example():
    # Przyklad uzytkownika: ryzyko 100 PLN, SL 0.0050, USDPLN 4.0, EURUSD vpp=100000
    # 100 / (0.0050 * 100000 * 4.0) = 100 / 2000 = 0.05 lota
    lots, reason = lots_for_risk(
        risk_amount_account=100.0,
        stop_distance_price=0.0050,
        value_per_point=100000.0,
        fx_to_account=4.0,
        min_lot=0.01,
        lot_step=0.01,
    )
    assert lots == 0.05
    assert reason == "OK"


def test_lots_for_risk_rounds_down_to_step():
    lots, reason = lots_for_risk(
        risk_amount_account=100.0,
        stop_distance_price=0.0050,
        value_per_point=100000.0,
        fx_to_account=4.0,
        min_lot=0.01,
        lot_step=0.05,
    )
    # 0.05 lota, krok 0.05 -> 0.05
    assert lots == 0.05
    assert reason == "OK"

    # Jeszcze mniej ryzyka: raw = 0.02, krok 0.05 -> floor do 0.00 -> ponizej min_lot
    lots2, reason2 = lots_for_risk(
        risk_amount_account=40.0,
        stop_distance_price=0.0050,
        value_per_point=100000.0,
        fx_to_account=4.0,
        min_lot=0.01,
        lot_step=0.05,
    )
    assert lots2 == 0.0
    assert reason2 == "PONIZEJ_MIN_LOT"


def test_lots_for_risk_no_value_per_point_gold():
    lots, reason = lots_for_risk(
        risk_amount_account=100.0,
        stop_distance_price=1.0,
        value_per_point=None,
        fx_to_account=4.0,
        min_lot=0.001,
        lot_step=0.001,
    )
    assert lots == 0.0
    assert reason == "UNVERIFIED_NO_LOTS"


def test_lots_for_risk_no_fx_rate():
    lots, reason = lots_for_risk(
        risk_amount_account=100.0,
        stop_distance_price=0.0050,
        value_per_point=100000.0,
        fx_to_account=None,
        min_lot=0.01,
        lot_step=0.01,
    )
    assert lots == 0.0
    assert reason == "BRAK_KURSU_FX"


def test_lots_for_risk_zero_risk():
    lots, reason = lots_for_risk(
        risk_amount_account=0.0,
        stop_distance_price=0.0050,
        value_per_point=100000.0,
        fx_to_account=4.0,
        min_lot=0.01,
        lot_step=0.01,
    )
    assert lots == 0.0
    assert reason == "RYZYKO_ZEROWE"


def test_lot_info_eurusd_ok():
    spec = INSTRUMENTS["eurusd"]["spec"]
    info = lot_info(spec, fx_to_account=4.0)
    assert info["value_per_point"] == 100000.0
    assert info["quote_ccy"] == "USD"
    assert info["min_lot"] == 0.01
    assert info["lot_step"] == 0.01
    assert info["fx_to_account"] == 4.0
    assert info["status"] == "OK"


def test_lot_info_gold_verified() -> None:
    spec = INSTRUMENTS["gold"]["spec"]
    info = lot_info(spec, fx_to_account=4.0)
    assert info["value_per_point"] == 100.0
    assert info["status"] == "OK"


def test_lot_info_us500_verified() -> None:
    spec = INSTRUMENTS["us500"]["spec"]
    info = lot_info(spec, fx_to_account=4.1387)
    assert info["value_per_point"] == 50.0
    assert info["quote_ccy"] == "USD"
    assert info["min_lot"] == 0.005
    assert info["lot_step"] == 0.005
    assert info["pip_size"] == 1.0
    assert info["fx_to_account"] == 4.1387
    assert info["verified"] is True
    assert info["value_per_point_verified"] is True
    assert info["min_lot_verified"] is True
    assert info["lot_step_verified"] is True
    assert info["pip_size_verified"] is False
    assert info["status"] == "OK"
    assert "xStation" in info["source"]


def test_lots_for_risk_us500_below_min_lot() -> None:
    # US500: ryzyko 100 PLN, SL 100 pkt, USDPLN 4.1387, vpp=50, min_lot=0.005
    # SL na 1 lot = 100 * 50 * 4.1387 = 20693.5 PLN -> lots_raw = 100/20693.5 = 0.0048
    # floor(0.0048 / 0.005) = 0 -> 0 lotow, PONIZEJ_MIN_LOT
    # Ryzyko przy min. locie: 0.005 * 100 * 50 * 4.1387 = 103.5 PLN > 100 PLN
    lots, reason = lots_for_risk(
        risk_amount_account=100.0,
        stop_distance_price=100.0,
        value_per_point=50.0,
        fx_to_account=4.1387,
        min_lot=0.005,
        lot_step=0.005,
    )
    assert lots == 0.0
    assert reason == "PONIZEJ_MIN_LOT"


def test_lot_info_all_spec_fields_present() -> None:
    spec = INSTRUMENTS["us500"]["spec"]
    info = lot_info(spec, fx_to_account=4.0)
    for key in (
        "contract_size_text",
        "value_per_point",
        "quote_ccy",
        "min_lot",
        "lot_step",
        "pip_size",
        "verified",
        "value_per_point_verified",
        "min_lot_verified",
        "lot_step_verified",
        "pip_size_verified",
        "source",
        "fx_to_account",
        "status",
    ):
        assert key in info
    assert info["value_per_point"] == 50.0
    assert info["quote_ccy"] == "USD"
    assert info["verified"] is True
    assert info["lot_step_verified"] is True
    assert "xStation" in info["source"]


def test_fx_rate_to_account_pln_and_quote():
    rates = {"USDPLN=X": 4.0, "GBPPLN=X": 5.0, "JPYPLN=X": 0.03, "EURPLN=X": 4.3}
    assert fx_rate_to_account("USD", rates) == 4.0
    assert fx_rate_to_account("GBP", rates) == 5.0
    assert fx_rate_to_account("JPY", rates) == 0.03
    assert fx_rate_to_account("EUR", rates) == 4.3
    assert fx_rate_to_account("PLN", rates) == 1.0
    assert fx_rate_to_account("XYZ", rates) is None
