"""Phase 4: playback stays on completed observations and the page owns the controls."""

from __future__ import annotations

import pandas as pd

from flight_dynamics.scene_model import build_flight_scene, build_scene
from flight_dynamics.scene_view import scene_html
from market_weather.weather_calculator import WeatherConfig, build_universe
from rrg_calculator import RRGCalculator
import numpy as np


def _scene():
    idx = pd.bdate_range("2023-01-02", periods=180)
    bank = 100 * np.cumprod(np.repeat(1.0011, 180))
    bank[0] = 100
    metal = 100 * np.cumprod(np.repeat(0.9992, 180))
    metal[0] = 100
    config = WeatherConfig.for_timeframe("daily", display_window=8)
    calculator = RRGCalculator(ema_roc_span=config.ema_roc_span, roc_shift=config.roc_shift, use_standard_jdk=False)
    universe = build_universe(
        {"Bank": pd.Series(bank, index=idx), "Metal": pd.Series(metal, index=idx)},
        pd.Series(1000.0, index=idx),
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank", "Metal": "Metal"},
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    return build_flight_scene(universe), universe


def test_timeline_is_only_completed_shared_dates():
    scene, universe = _scene()
    assert 2 <= len(scene["frames"]) <= 8
    stamps = [pd.Timestamp(frame["date"]) for frame in scene["frames"]]
    assert stamps == sorted(set(stamps))
    for stamp in stamps:
        assert stamp in universe.dates
        for history in universe.sectors.values():
            row = history.frame.loc[stamp]
            assert pd.notna(row["rs_ratio"])
            assert pd.notna(row["rs_momentum"])
            assert pd.notna(row["rs_acceleration"])
    assert scene["frames"][0]["index"] == 0
    assert scene["frames"][-1]["index"] == len(scene["frames"]) - 1
    assert scene["frames"][-1]["top"]["symbols"]


def test_playback_page_has_the_controls_and_keeps_the_financial_names():
    html = scene_html(build_scene(
        [
            {
                "symbol": "A",
                "name": "Alpha",
                "color": "#22d3ee",
                "samples": [
                    {"date": "01 Jan 2024", "x": 99, "y": 101, "z": 102},
                    {"date": "08 Jan 2024", "x": 101, "y": 103, "z": 99},
                ],
            }
        ],
        share_acceleration_scale=True,
    ))
    for token in (
        'id="play"',
        'id="pause"',
        'id="scrub"',
        'id="prev"',
        'id="next"',
        'id="speed"',
        "0.5×",
        "Show all",
        "Reset view",
        "playbackSpeed",
        "focusSymbols",
        "focusRegion",
        "aimedRegion",
        "Pause",
    ):
        assert token in html
    assert "Relative Strength" not in html
    assert "Leading" not in html
    assert "Lagging" not in html
    assert "RS-Ratio" not in html
    assert "RS-Momentum" not in html
