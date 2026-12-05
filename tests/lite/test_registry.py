"""Testy rejestru sygnałów (lite/registry.py). Używa tmp_path — offline."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from lite.registry import (
    SignalRegistry,
    STATUS_OCZEKUJE,
    STATUS_W_TOKU,
    STATUS_ZAKONCZONY,
    WYNIK_CZAS,
    WYNIK_POMINIETY,
    WYNIK_SL,
    WYNIK_TP,
    WYNIK_OTWARTY,
)


def _make_registry(tmp_path):
    return SignalRegistry(state_dir=tmp_path / "state")


def _swing(entry=100.0, stop=99.0, target=102.0, direction="LONG", rr=2.0):
    return {
        "symbol": "eurusd",
        "direction": direction,
        "signal": {
            "type": "engulfing",
            "entry": entry,
            "stop": stop,
            "target": target,
            "rr": rr,
        },
        "date": "2026-12-05T00:00:00+00:00",
        "valid_until": "2026-12-08T00:00:00+00:00",
    }


def _row(open_, high, low, close, date="2026-12-07T00:00:00+00:00"):
    return {"open": open_, "high": high, "low": low, "close": close, "date": date}


def test_add_signal_oczekuje(tmp_path):
    reg = _make_registry(tmp_path)
    rec = reg.add_signal("eurusd", _swing(), atr=0.5)
    assert rec["status"] == STATUS_OCZEKUJE
    assert rec["wynik"] == WYNIK_OTWARTY
    assert reg.get_active("eurusd") is not None


def test_jeden_aktywny_na_symbol(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(), atr=0.5)
    rec2 = reg.add_signal("eurusd", _swing(entry=101.0), atr=0.5)
    assert rec2 is reg.get_active("eurusd")
    assert len(reg.get_all()) == 1


def test_wejscie_w_zakresie(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(entry=100.0), atr=0.5)
    # open=100.1, |100.1-100| <= 0.5*0.5=0.25 -> w zakresie
    reg.update_daily("eurusd", _row(open_=100.1, high=101.0, low=99.0, close=100.5), atr=0.5)
    rec = reg.get_active("eurusd")
    assert rec["status"] == STATUS_W_TOKU
    assert rec["cena_wejscia"] == 100.0


def test_luka_wejścia_pominięty(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(entry=100.0), atr=0.5)
    # open=101.0, |101-100|=1.0 > 0.25 -> pominięty
    reg.update_daily("eurusd", _row(open_=101.0, high=101.5, low=100.5, close=101.0), atr=0.5)
    rec = [r for r in reg.get_all() if r["symbol"] == "eurusd"][0]
    assert rec["status"] == STATUS_ZAKONCZONY
    assert rec["wynik"] == WYNIK_POMINIETY


def test_tp(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(entry=100.0, stop=99.0, target=102.0, rr=2.0), atr=0.5)
    # Dzień 1: wejście w zakresie (open=100)
    reg.update_daily("eurusd", _row(open_=100.0, high=101.0, low=99.0, close=100.0), atr=0.5)
    # Dzień 2: dotknięcie TP
    reg.update_daily("eurusd", _row(open_=100.5, high=102.5, low=99.5, close=102.0,
                                     date="2026-12-08T00:00:00+00:00"), atr=0.5)
    rec = [r for r in reg.get_all() if r["symbol"] == "eurusd"][0]
    assert rec["status"] == STATUS_ZAKONCZONY
    assert rec["wynik"] == WYNIK_TP
    assert rec["wynik_R"] == 2.0


def test_sl(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(entry=100.0, stop=99.0, target=102.0, rr=2.0), atr=0.5)
    reg.update_daily("eurusd", _row(open_=100.0, high=101.0, low=99.0, close=100.0), atr=0.5)
    reg.update_daily("eurusd", _row(open_=100.5, high=101.0, low=98.5, close=99.0,
                                     date="2026-12-08T00:00:00+00:00"), atr=0.5)
    rec = [r for r in reg.get_all() if r["symbol"] == "eurusd"][0]
    assert rec["wynik"] == WYNIK_SL
    assert rec["wynik_R"] == -1.0


def test_sl_i_tp_samego_dnia_sl(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(entry=100.0, stop=99.0, target=102.0, rr=2.0), atr=0.5)
    # high>=target i low<=stop -> SL (konserwatywnie)
    reg.update_daily("eurusd", _row(open_=100.0, high=101.0, low=99.0, close=100.0), atr=0.5)
    reg.update_daily("eurusd", _row(open_=100.0, high=103.0, low=98.0, close=100.0,
                                     date="2026-12-08T00:00:00+00:00"), atr=0.5)
    rec = [r for r in reg.get_all() if r["symbol"] == "eurusd"][0]
    assert rec["wynik"] == WYNIK_SL
    assert rec["wynik_R"] == -1.0


def test_wyjszenie_czasowe_po_20(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(entry=100.0, stop=90.0, target=120.0, rr=2.0), atr=0.5)
    reg.update_daily("eurusd", _row(open_=100.0, high=101.0, low=99.0, close=100.0,
                                     date="2026-12-07T00:00:00+00:00"), atr=0.5)
    rec = reg.get_active("eurusd")
    assert rec["status"] == STATUS_W_TOKU
    # 20 dni później, bez dotknięcia SL/TP -> czas
    reg.update_daily("eurusd", _row(open_=101.0, high=101.5, low=100.5, close=101.0,
                                     date="2026-12-27T00:00:00+00:00"), atr=0.5)
    rec = [r for r in reg.get_all() if r["symbol"] == "eurusd"][0]
    assert rec["status"] == STATUS_ZAKONCZONY
    assert rec["wynik"] == WYNIK_CZAS
    # wynik_R = (101-100)/10 = 0.1
    assert rec["wynik_R"] == pytest.approx(0.1)


def test_zapis_atomowy_brak_pliku_tmp(tmp_path):
    reg = _make_registry(tmp_path)
    reg.add_signal("eurusd", _swing(), atr=0.5)
    reg.save()
    state_dir = tmp_path / "state"
    tmp_files = list(state_dir.glob("*.tmp"))
    assert len(tmp_files) == 0
    assert (state_dir / "signals_history.json").is_file()
    data = json.loads((state_dir / "signals_history.json").read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert len(data["signals"]) == 1