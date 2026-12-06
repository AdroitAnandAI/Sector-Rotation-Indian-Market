"""Phase 5: the landscape is the only view and it reads the existing indices."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from sector_rotation_dynamics.dashboard import _public_error, cache_token
from sector_history import HistoryConfig


def test_app_shows_only_the_sector_rotation_landscape():
    source = Path("app.py").read_text()
    assert "def _render_sector_rotation_dynamics" in source
    assert "def render_dashboard" in source
    assert "About Visualization" in source
    assert "Acceleration Index" in source
    assert "sipmanager" not in source
    assert "placetrade" not in source
    assert "plotly" not in source
    assert "st.radio" not in source


def test_cache_token_changes_when_the_last_close_changes():
    idx = pd.bdate_range("2024-01-02", periods=4)
    config = HistoryConfig.for_timeframe("weekly")
    prices = {"Bank": pd.Series([100, 101, 102, 103], index=idx, dtype=float)}
    benchmark = pd.Series([1000, 1000, 1000, 1000], index=idx, dtype=float)
    first = cache_token(prices, benchmark, config, "NIFTY")
    moved = prices["Bank"].copy()
    moved.iloc[-1] = 110
    second = cache_token({"Bank": moved}, benchmark, config, "NIFTY")
    assert first != second
    assert first == cache_token(prices, benchmark, config, "NIFTY")


def test_builder_errors_stay_readable():
    message = _public_error("These names do not yet share a completed date with all three indices.")
    assert "indices" in message
    assert message == _public_error("No name has enough completed history for the landscape")


def test_sector_rotation_modules_do_not_reimplement_the_calculator():
    root = Path("src/sector_rotation_dynamics")
    text = "\n".join(path.read_text() for path in root.glob("*.py"))
    assert "ewm(" not in text
    assert "rolling(" not in text
    assert "performance_index(" not in text
    assert "velocity_index(" not in text
    assert "scene_from_prices" in text
    assert "build_universe" in text
    dashboard = (root / "dashboard.py").read_text()
    assert 'scene["tail_count"] = count' in dashboard
    assert "holders[count - 1]" in dashboard
