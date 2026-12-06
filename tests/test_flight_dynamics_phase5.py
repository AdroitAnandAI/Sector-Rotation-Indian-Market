"""Phase 5: the flight view sits beside the existing chart and does not rename the series."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from flight_dynamics.dashboard import _public_error, cache_token
from market_weather.weather_calculator import WeatherConfig


def test_app_keeps_the_current_chart_as_the_first_view():
    source = Path("app.py").read_text()
    options = '["Current chart", "Market Weather", "Financial Flight Dynamics"]'
    assert options in source
    assert source.index('"Current chart"') < source.index('"Financial Flight Dynamics"')
    assert "def _render_flight_dynamics" in source
    assert "create_rrg_chart(" in source
    assert "sipmanager" not in source
    assert "placetrade" not in source


def test_cache_token_changes_when_the_last_close_changes():
    idx = pd.bdate_range("2024-01-02", periods=4)
    config = WeatherConfig.for_timeframe("weekly")
    prices = {"Bank": pd.Series([100, 101, 102, 103], index=idx, dtype=float)}
    benchmark = pd.Series([1000, 1000, 1000, 1000], index=idx, dtype=float)
    first = cache_token(prices, benchmark, config, "NIFTY")
    moved = prices["Bank"].copy()
    moved.iloc[-1] = 110
    second = cache_token({"Bank": moved}, benchmark, config, "NIFTY")
    assert first != second
    assert first == cache_token(prices, benchmark, config, "NIFTY")


def test_builder_errors_do_not_surface_the_old_series_names():
    message = _public_error("Sectors do not share a date with excess return, RS-Ratio, and RS-Momentum")
    assert "RS-Ratio" not in message
    assert "RS-Momentum" not in message
    assert "Relative Strength" not in message
    assert "indices" in message


def test_flight_modules_do_not_reimplement_the_calculator():
    root = Path("src/flight_dynamics")
    text = "\n".join(path.read_text() for path in root.glob("*.py"))
    assert "ewm(" not in text
    assert "rolling(" not in text
    assert "calculate_rs" not in text
    assert "calculate_momentum" not in text
    assert "scene_from_prices" in text
    assert "build_universe" in text
    dashboard = (root / "dashboard.py").read_text()
    assert 'scene["tail_count"] = count' in dashboard
    assert "holders[count - 1]" in dashboard
