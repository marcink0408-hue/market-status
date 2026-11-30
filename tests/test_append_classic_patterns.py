import pandas as pd
import numpy as np
from unittest.mock import patch

from analysis.classic_patterns import (
    append_classic_patterns,
    CLASSIC_PATH,
    CLASSIC_STATE_PATH,
    CLASSIC_PATTERN_TIMEFRAMES,
)


def _make_candle(t, open_, high, low, close):
    return {"time": t, "open": open_, "high": high, "low": low, "close": close}


def _make_result(symbol, timeframes_data):
    charts = {}
    for tf_raw, candles in timeframes_data.items():
        charts[tf_raw] = {"candles": candles}
    return {"symbol": symbol, "_charts": charts}


def _redirect_paths(tmp_path):
    analysis_module = __import__("analysis.classic_patterns", fromlist=["x"])
    analysis_module.CLASSIC_PATH = tmp_path / "classic_patterns.json"
    analysis_module.CLASSIC_STATE_PATH = tmp_path / "classic_patterns_state.json"


class TestAppendClassicPatternsBasic:

    def test_ohlc_and_utc_index(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [
            _make_candle(base + 3600, 100.0, 105.0, 99.0, 101.0),
            _make_candle(base, 99.0, 104.0, 98.0, 100.0),
            _make_candle(base + 7200, 101.0, 106.0, 100.0, 102.0),
        ]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        mock_rd.assert_called_once()
        df = mock_rd.call_args[0][0][("w20", "4H")]
        assert list(df.columns) == ["open", "high", "low", "close"]
        assert isinstance(df.index, pd.DatetimeIndex)
        assert str(df.index.tz) == "UTC"
        assert df.index.is_monotonic_increasing
        assert df.iloc[0]["open"] == 99.0

    def test_sorting_chronological(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [
            _make_candle(base + 7200, 101.0, 106.0, 100.0, 102.0),
            _make_candle(base, 99.0, 104.0, 98.0, 100.0),
            _make_candle(base + 3600, 100.0, 105.0, 99.0, 101.0),
        ]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        df = mock_rd.call_args[0][0][("w20", "4H")]
        times = list(df.index)
        assert times == sorted(times)

    def test_filters_invalid_candles(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [
            _make_candle(base, 100.0, 105.0, 99.0, 101.0),
            _make_candle(base + 3600, None, 105.0, 99.0, 101.0),
            _make_candle(base + 7200, 100.0, float("nan"), 99.0, 101.0),
            _make_candle(base + 10800, 100.0, 105.0, 99.0, float("inf")),
            _make_candle(None, 100.0, 105.0, 99.0, 101.0),
            _make_candle(base + 14400, 105.0, 100.0, 99.0, 101.0),
        ]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        df = mock_rd.call_args[0][0][("w20", "4H")]
        assert len(df) == 1

    def test_ignores_unsupported_timeframes(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        results = [_make_result("w20", {"15M": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        mock_rd.assert_not_called()

    def test_daily_mapping_to_1d(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        results = [_make_result("w20", {"Daily": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        call_args = mock_rd.call_args[0][0]
        assert ("w20", "1D") in call_args

    def test_empty_results(self, tmp_path):
        _redirect_paths(tmp_path)
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns([])
        mock_rd.assert_not_called()

    def test_missing_charts(self, tmp_path):
        _redirect_paths(tmp_path)
        results = [{"symbol": "w20"}]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        mock_rd.assert_not_called()

    def test_missing_candles(self, tmp_path):
        _redirect_paths(tmp_path)
        results = [_make_result("w20", {"4H": []})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        mock_rd.assert_not_called()

    def test_all_candles_invalid(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [
            _make_candle(base, None, 105.0, 99.0, 101.0),
            _make_candle(base + 3600, 100.0, float("nan"), 99.0, 101.0),
        ]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        mock_rd.assert_not_called()

    def test_no_symbol(self, tmp_path):
        _redirect_paths(tmp_path)
        results = [{"_charts": {}}]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        mock_rd.assert_not_called()

    def test_symbols_isolation(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles_w20 = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        candles_us500 = [_make_candle(base, 200.0, 205.0, 199.0, 201.0)]
        results = [
            _make_result("w20", {"4H": candles_w20}),
            _make_result("us500", {"4H": candles_us500}),
        ]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        call_args = mock_rd.call_args[0][0]
        assert ("w20", "4H") in call_args
        assert ("us500", "4H") in call_args
        assert call_args[("w20", "4H")].iloc[0]["open"] == 100.0
        assert call_args[("us500", "4H")].iloc[0]["open"] == 200.0


class TestAppendClassicPatternsRunDetection:

    def test_calls_run_detection_all_with_state(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_state = {"schema_version": 2, "symbols": {}}
            mock_rd.return_value = (mock_state, {})
            append_classic_patterns(results)
        mock_rd.assert_called_once()
        args, _ = mock_rd.call_args
        assert len(args) == 2
        assert isinstance(args[1], dict)

    def test_uses_load_state(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            with patch("analysis.classic_patterns.load_state") as mock_ls:
                mock_ls.return_value = {"schema_version": 2, "symbols": {}}
                append_classic_patterns(results)
                mock_ls.assert_called_once()


class TestAppendClassicPatternsNoDoubleCall:

    def test_single_call_to_run_detection_all(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        assert mock_rd.call_count == 1

    def test_no_call_on_empty_after_validation(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles = [
            _make_candle(base, None, 105.0, 99.0, 101.0),
            _make_candle(base + 3600, 100.0, float("nan"), 99.0, 101.0),
        ]
        results = [_make_result("w20", {"4H": candles})]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
            mock_rd.assert_not_called()

    def test_no_double_call_multiple_timeframes(self, tmp_path):
        _redirect_paths(tmp_path)
        base = 1767223200
        candles_1h = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        candles_4h = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        candles_1d = [_make_candle(base, 100.0, 105.0, 99.0, 101.0)]
        results = [
            _make_result("w20", {"1H": candles_1h, "4H": candles_4h, "1D": candles_1d}),
        ]
        with patch("analysis.classic_patterns.run_detection_all") as mock_rd:
            mock_rd.return_value = ({}, {})
            append_classic_patterns(results)
        assert mock_rd.call_count == 1
        call_args = mock_rd.call_args[0][0]
        assert ("w20", "1H") in call_args
        assert ("w20", "4H") in call_args
        assert ("w20", "1D") in call_args