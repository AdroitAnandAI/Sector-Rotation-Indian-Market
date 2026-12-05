"""Phase 2: wind direction, speed, and glow follow RS-Momentum and its acceleration."""

from __future__ import annotations

import numpy as np

from market_weather.terrain_generator import IslandShape
from market_weather.weather_calculator import ScaleBook, WeatherConfig, build_universe
from market_weather.weather_visualizer import build_static_figure, build_wind_figure
from market_weather.wind_field import glow_opacity, island_wind, signed_step
from rrg_calculator import RRGCalculator
import pandas as pd


def _shape(momentum: float, acceleration: float, sigma: float = 0.9) -> IslandShape:
    return IslandShape(
        symbol="Bank",
        name="Bank",
        x=1.0,
        y=-2.0,
        height=0.4,
        sigma=sigma,
        orientation=1,
        acceleration=acceleration,
        rs_ratio=101.0,
        rs_momentum=momentum,
        excess_return=0.02,
        relative_price=1.1,
        rank=1,
        hover="Bank",
    )


def _scales() -> ScaleBook:
    return ScaleBook(momentum_limit=4.0, rs_low=98.0, rs_high=102.0, accel_limit=0.8)


def _heads(wind: dict, origin=(1.0, -2.0)) -> list[float]:
    angles = []
    xs, ys = wind["x"], wind["y"]
    for index in range(1, len(xs), 3):
        if xs[index] is None:
            continue
        angles.append(float(np.arctan2(ys[index] - origin[1], xs[index] - origin[0])))
    return angles


def test_direction_and_speed_follow_momentum():
    config = WeatherConfig.for_timeframe("weekly")
    scales = _scales()
    assert signed_step(104.0, scales, config) > 0
    assert signed_step(96.0, scales, config) < 0
    assert abs(signed_step(104.0, scales, config)) > abs(signed_step(101.0, scales, config))
    assert signed_step(100.05, scales, config) == 0.0
    # A reverse mountain can still have positive momentum. Wind follows momentum.
    rising = _heads(island_wind(_shape(104.0, 0.2), scales, config, frame=0))
    later = _heads(island_wind(_shape(104.0, 0.2), scales, config, frame=1))
    assert later[0] > rising[0]
    falling_now = _heads(island_wind(_shape(96.0, -0.2), scales, config, frame=0))
    falling_next = _heads(island_wind(_shape(96.0, -0.2), scales, config, frame=1))
    assert falling_next[0] < falling_now[0]


def test_calm_arrows_do_not_travel():
    config = WeatherConfig.for_timeframe("weekly")
    scales = _scales()
    now = island_wind(_shape(100.05, 0.0), scales, config, frame=0)
    later = island_wind(_shape(100.05, 0.0), scales, config, frame=6)
    assert now["x"] == later["x"]
    assert now["y"] == later["y"]


def test_glow_follows_acceleration_and_replay_is_identical():
    scales = _scales()
    assert glow_opacity(0.8, scales) > glow_opacity(0.0, scales) > glow_opacity(-0.8, scales)
    config = WeatherConfig.for_timeframe("weekly")
    shape = _shape(103.0, 0.4)
    assert island_wind(shape, scales, config, 3) == island_wind(shape, scales, config, 3)


def test_wind_figure_moves_particles_and_leaves_terrain_fixed():
    idx = pd.date_range("2022-01-07", periods=160, freq="W-FRI")

    def path(early, late, switch=18):
        steps = np.array([early] * (160 - switch) + [late] * switch)
        return pd.Series(100 * np.cumprod(1 + steps), index=idx)

    config = WeatherConfig.for_timeframe("weekly", display_window=8)
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=False,
    )
    universe = build_universe(
        {"Bank": path(0.0, 0.03), "Pharma": path(0.0, -0.02)},
        path(0.001, 0.001),
        calculator,
        config,
        as_of=pd.Timestamp("2026-01-01"),
    )
    static = build_static_figure(universe)
    assert len(static.frames) == 0
    figure = build_wind_figure(universe, motion_frames=10)
    assert len(figure.frames) == 10
    assert figure.frames[0].data[0].x != figure.frames[4].data[0].x
    surfaces = [trace for trace in figure.data if trace.type == "surface"]
    assert len(surfaces) == 2
    # Frames replace only the wind traces, so the terrain traces stay in the base figure.
    assert all(trace.name.startswith("wind-") for trace in figure.frames[0].data)
