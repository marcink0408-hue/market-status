import pandas as pd
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from analysis.setup_lifecycle import (
    SetupLifecycle,
    manage_lifecycle,
    STATUS_AKTYWNY,
    STATUS_POTWIERDZONY,
    STATUS_WYGASŁY,
)


def make_4h_df(bars=50, base=100.0):
    index = pd.date_range("2026-01-01", periods=bars, freq="4h", tz="UTC")
    close = pd.Series([base + i * 0.1 for i in range(bars)], index=index)
    return pd.DataFrame({
        "open": close - 0.05, "high": close + 0.2,
        "low": close - 0.2, "close": close,
    }, index=index)


def make_1h_df(closes, now=None):
    if now is None:
        now = datetime.now(timezone.utc)
    n = len(closes)
    index = [now - timedelta(hours=n - i) for i in range(n)]
    close = pd.Series(closes, index=index)
    return pd.DataFrame({
        "open": close - 0.05, "high": close + 0.2,
        "low": close - 0.2, "close": close,
    }, index=pd.DatetimeIndex(index))


class TestManageLifecycleArgumentOrder:
    def test_manage_lifecycle_passes_correct_args_to_update(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df_4h = make_4h_df(45)
        current_bar_index = 40
        df_1h = make_1h_df([100.0, 100.1])

        with patch.object(SetupLifecycle, "update") as mock_update:
            mock_update.return_value = {"status": STATUS_AKTYWNY}
            manage_lifecycle(
                symbol="test_symbol",
                direction="LONG",
                readiness_pct=40,
                trigger_confirmed=False,
                blockers=[],
                invalidation_level=90.0,
                entry=100.0,
                stop=95.0,
                target=110.0,
                df_4h=df_4h,
                current_bar_index=current_bar_index,
                df_1h=df_1h,
                data_fresh=True,
                state_path=state_path,
            )
        args, _ = mock_update.call_args
        assert args[8] is df_4h
        assert args[9] == current_bar_index
        assert args[10] is df_1h

    def test_manage_lifecycle_works_with_df_1h(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df_4h = make_4h_df(45)
        df_1h = make_1h_df([100.0, 100.1])

        lifecycle = SetupLifecycle("test_symbol_arg_order", state_path=state_path)
        result = manage_lifecycle(
            symbol="test_symbol_arg_order",
            direction="LONG",
            readiness_pct=85,
            trigger_confirmed=True,
            blockers=[],
            invalidation_level=90.0,
            entry=100.0,
            stop=95.0,
            target=110.0,
            df_4h=df_4h,
            current_bar_index=40,
            df_1h=df_1h,
            data_fresh=True,
            state_path=state_path,
        )
        assert result["status"] == STATUS_POTWIERDZONY


class TestLastClosedBarIndexTypeCheck:
    def test_last_closed_bar_index_with_valid_int(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df = make_4h_df(45)
        lifecycle = SetupLifecycle("test_valid_int", state_path=state_path)
        result = lifecycle._last_closed_bar_index(df, 44)
        assert result is not None
        assert isinstance(result, int)
        assert result >= 0

    def test_dataframe_as_index_returns_none_no_exception(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df = make_4h_df(5)
        lifecycle = SetupLifecycle("test_df_as_index", state_path=state_path)
        result = lifecycle._last_closed_bar_index(df, df)
        assert result is None

    def test_negative_index_returns_none(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df = make_4h_df(5)
        lifecycle = SetupLifecycle("test_negative", state_path=state_path)
        result = lifecycle._last_closed_bar_index(df, -1)
        assert result is None

    def test_bool_as_index_returns_none(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df = make_4h_df(5)
        lifecycle = SetupLifecycle("test_bool_index", state_path=state_path)
        result = lifecycle._last_closed_bar_index(df, True)
        assert result is None
        result = lifecycle._last_closed_bar_index(df, False)
        assert result is None

    def test_invalid_tz_naive_timestamp_returns_none(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        index = pd.DatetimeIndex([
            pd.Timestamp("2026-06-15T08:00:00"),
            pd.Timestamp("2026-06-15T12:00:00"),
        ])
        close = pd.Series([100.0, 100.1], index=index)
        df = pd.DataFrame({
            "open": close - 0.05, "high": close + 0.2,
            "low": close - 0.2, "close": close,
        }, index=index)
        lifecycle = SetupLifecycle("test_no_tz", state_path=state_path)
        result = lifecycle._last_closed_bar_index(df, 1)
        assert result is None

    def test_unclosed_candle_returns_previous_index(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        now = datetime.now(timezone.utc)
        unclosed_ts = now + timedelta(hours=1)
        index = pd.DatetimeIndex([
            pd.Timestamp("2026-01-02T16:00:00", tz="UTC"),
            pd.Timestamp(unclosed_ts),
        ])
        close = pd.Series([100.0, 100.1], index=index)
        df = pd.DataFrame({
            "open": close - 0.05, "high": close + 0.2,
            "low": close - 0.2, "close": close,
        }, index=index)
        lifecycle = SetupLifecycle("test_unclosed", state_path=state_path)
        result = lifecycle._last_closed_bar_index(df, 1)
        assert result == 0

    def test_update_with_dataframe_as_index_preserves_state(self, tmp_path):
        state_path = tmp_path / "setup_state.json"
        df_closed = make_4h_df(5)
        lifecycle = SetupLifecycle("test_preserve_state", state_path=state_path)
        result_before = lifecycle.update(
            direction="LONG", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0,
            target=110.0, df_4h=df_closed, current_bar_index=4, data_fresh=True,
        )
        assert result_before["status"] == STATUS_AKTYWNY
        state_before = lifecycle.get_state()

        result = lifecycle.update(
            direction="LONG", readiness_pct=40, trigger_confirmed=False,
            blockers=[], invalidation_level=90.0, entry=100.0, stop=95.0,
            target=110.0, df_4h=df_closed, current_bar_index=df_closed, data_fresh=True,
        )
        state_after = lifecycle.get_state()
        assert state_before == state_after
        assert result["status"] == state_before["status"]