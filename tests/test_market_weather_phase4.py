"""Phase 4: panel readings come from the cached universe, and the chart view stays available."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_weather.dashboard import cache_token, rotation_groups, sector_brief
from market_weather.weather_calculator import WeatherConfig, build_universe
from rrg_calculator import RRGCalculator


def _universe():
    idx = pd.date_range("2022-01-07", periods=140, freq="W-FRI")

    def path(early, late, switch=16):
        steps = np.array([early] * (140 - switch) + [late] * switch)
        return pd.Series(100 * np.cumprod(1 + steps), index=idx)

    config = WeatherConfig.for_timeframe("weekly", display_window=10)
    calculator = RRGCalculator(ema_roc_span=config.ema_roc_span, roc_shift=config.roc_shift, use_standard_jdk=False)
    prices = {"Bank": path(0.0, 0.025), "Pharma": path(0.0, -0.02)}
    benchmark = path(0.001, 0.001)
    universe = build_universe(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank", "Pharma": "Pharma"},
        as_of=pd.Timestamp("2026-01-01"),
    )
    return universe, prices, benchmark, config


def test_sector_brief_matches_the_stored_readings():
    universe, _, _, _ = _universe()
    brief = sector_brief(universe, "Bank")
    assert brief is not None
    when = universe.dates[-1]
    row = universe.sectors["Bank"].frame.loc[when]
    assert brief["rs_ratio"] == float(row["rs_ratio"])
    assert brief["rs_momentum"] == float(row["rs_momentum"])
    assert brief["excess_return"] == float(row["excess_return"])
    assert brief["name"] == "Bank"
    assert brief["state"]
    assert "Bank" in brief["narrative"]
    assert len(brief["rs_ratio_path"]) >= 2
    assert len(brief["excess_path"]) == len(universe.dates)


def test_rotation_groups_only_name_selected_sectors():
    universe, _, _, _ = _universe()
    groups = rotation_groups(universe)
    known = {"Bank", "Pharma"}
    for title in ("Emerging Strength", "Established Strength", "Losing Momentum", "Deteriorating Strength"):
        assert set(groups[title]).issubset(known)
    assert set(groups["Biggest rank improvements"]).issubset(known)
    assert set(groups["Biggest rank declines"]).issubset(known)


def test_cache_token_changes_when_the_last_close_changes():
    _, prices, benchmark, config = _universe()
    first = cache_token(prices, benchmark, config, "NIFTY")
    moved = prices["Bank"].copy()
    moved.iloc[-1] = float(moved.iloc[-1]) + 5
    second = cache_token({"Bank": moved, "Pharma": prices["Pharma"]}, benchmark, config, "NIFTY")
    assert first != second
    assert first == cache_token(prices, benchmark, config, "NIFTY")


def test_app_keeps_the_existing_chart_beside_the_weather_view():
    source = Path("app.py").read_text()
    assert '["Current chart", "Market Weather", "Financial Flight Dynamics"]' in source
    assert "create_rrg_chart(" in source
    assert "sipmanager" not in source
    assert "placetrade" not in source
    assert "pfanalyzer" not in source
