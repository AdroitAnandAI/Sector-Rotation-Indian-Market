"""Checks for Kite candle resampling. Run: PYTHONPATH=src python tests/test_kite_resample.py"""
from __future__ import annotations

import pandas as pd

from loaders.KiteLoader import INDEX_ALIASES, KiteLoader, _norm
from loaders.ohlc_utils import resample_ohlc


def _daily(start: str, n: int, close0: float = 100.0) -> pd.DataFrame:
    idx = pd.bdate_range(start, periods=n)
    close = [close0 + i for i in range(n)]
    return pd.DataFrame(
        {
            "Open": close,
            "High": [c + 1 for c in close],
            "Low": [c - 1 for c in close],
            "Close": close,
            "Volume": [10.0] * n,
        },
        index=idx,
    )


def test_daily_keeps_last_period() -> None:
    out = resample_ohlc(_daily("2024-01-02", 10), "daily", 4, "TEST")
    assert out is not None
    assert len(out) == 4
    assert out["Close"].iloc[-1] == 109


def test_weekly_drops_incomplete_week() -> None:
    # Tuesday 2024-01-16 is 3 days before Friday 2024-01-19, so that week is dropped.
    df = _daily("2024-01-02", 11)  # through Tue 2024-01-16
    assert df.index[-1] == pd.Timestamp("2024-01-16")
    out = resample_ohlc(df, "weekly", 20, "TEST")
    assert out is not None
    assert out.index[-1] == pd.Timestamp("2024-01-12")


def test_weekly_keeps_near_friday() -> None:
    df = _daily("2024-01-02", 13)  # through Thu 2024-01-18, one day before Friday
    out = resample_ohlc(df, "weekly", 20, "TEST")
    assert out is not None
    assert out.index[-1] == pd.Timestamp("2024-01-19")


def test_monthly_groups_and_trims() -> None:
    df = _daily("2024-01-02", 45)
    out = resample_ohlc(df, "monthly", 1, "TEST")
    assert out is not None
    assert len(out) == 1


def test_empty_returns_none() -> None:
    assert resample_ohlc(pd.DataFrame(), "daily", 5, "TEST") is None


def test_kite_symbol_resolution() -> None:
    loader = KiteLoader.__new__(KiteLoader)
    loader._eq_map = {"RELIANCE": 11, "BANKBEES": 12}
    loader._idx_map = {
        _norm("NIFTY BANK"): 21,
        _norm("NIFTY FIN SERVICE"): 22,
        _norm("NIFTY INFRA"): 23,
    }
    loader._token_cache = {}
    assert loader._resolve_token("RELIANCE-EQ") == 11
    assert loader._resolve_token("BANKBEES-EQ") == 12
    assert loader._resolve_token("Nifty Financial Services") == 22
    assert loader._resolve_token("Nifty Infrastructure") == 23
    assert loader._resolve_token("NIFTY Bank") == 21
    assert loader._resolve_token("NOT-A-SYMBOL") is None
    assert _norm("Nifty Financial Services") in INDEX_ALIASES


def test_missing_kite_credentials_fail_before_network() -> None:
    try:
        KiteLoader(config={"EXCHANGE": "NSE"}, tf="daily", period=10)
    except ValueError as e:
        assert "KITE_API_KEY" in str(e)
    else:
        raise AssertionError("expected missing credentials to raise ValueError")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"ok {name}")
    print("all passed")
