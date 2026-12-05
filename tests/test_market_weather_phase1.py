"""Phase 1: excess return, momentum amplitude, relative-strength width, acceleration colour."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from market_weather.terrain_generator import layout_positions, shape_from_values, shapes_for_date
from market_weather.weather_calculator import (
    ScaleBook,
    WeatherConfig,
    build_universe,
    drop_incomplete_period,
    excess_return,
    rs_acceleration,
)
from market_weather.weather_visualizer import build_static_figure
from rrg_calculator import RRGCalculator


def _daily(start: str, n: int, step: float, level: float = 100.0) -> pd.Series:
    idx = pd.bdate_range(start, periods=n)
    close = level * np.cumprod(np.repeat(1.0 + step, n))
    close[0] = level
    return pd.Series(close, index=idx)


def _universe(steps: dict[str, float], n: int = 160):
    config = WeatherConfig.for_timeframe("daily")
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=False,
    )
    prices = {name: _daily("2023-01-02", n, step) for name, step in steps.items()}
    benchmark = _daily("2023-01-02", n, 0.0, level=1000.0)
    universe = build_universe(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name="NIFTY",
        names={name: name.title() for name in prices},
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    return universe, calculator, prices, benchmark


def test_excess_return_is_sector_minus_benchmark():
    idx = pd.bdate_range("2024-01-02", periods=8)
    sector = pd.Series([100, 100, 100, 100, 100, 110, 110, 110], index=idx, dtype=float)
    benchmark = pd.Series([50, 50, 50, 50, 50, 55, 55, 55], index=idx, dtype=float)
    excess = excess_return(sector, benchmark, window=4, gap_limit_days=5)
    # 110/100 - 1 = 0.10 and 55/50 - 1 = 0.10, so excess is 0 at the first comparable bar.
    assert excess.iloc[4] == pytest.approx(0.0)
    sector.iloc[5:] = [120, 120, 120]
    excess = excess_return(sector, benchmark, window=4, gap_limit_days=5)
    assert excess.iloc[5] == pytest.approx((120 / 100 - 1) - (55 / 50 - 1))


def test_acceleration_does_not_cross_a_gap():
    early = pd.bdate_range("2024-01-02", periods=8)
    late = pd.bdate_range("2024-03-01", periods=6)
    idx = early.append(late)
    momentum = pd.Series(np.linspace(100, 102, len(idx)), index=idx)
    accel = rs_acceleration(momentum, gap_limit_days=5)
    assert not np.isfinite(accel.iloc[8])
    assert np.isfinite(accel.iloc[9])


def test_indicators_match_the_existing_calculator():
    universe, calculator, prices, benchmark = _universe({"Bank": 0.0015, "Metal": -0.0008})
    bank = universe.sectors["Bank"].frame
    joined = pd.concat(
        [prices["Bank"].rename("s"), benchmark.rename("b")],
        axis=1,
        join="inner",
    ).dropna()
    expected_rs = calculator.calculate_rs(joined["s"], joined["b"])
    expected_mo = calculator.calculate_momentum(expected_rs)
    pd.testing.assert_series_equal(bank["rs_ratio"], expected_rs, check_names=False)
    pd.testing.assert_series_equal(bank["rs_momentum"], expected_mo, check_names=False)


def test_missing_close_is_not_forward_filled():
    universe, _, prices, _ = _universe({"Bank": 0.001})
    hole = prices["Bank"].index[80]
    prices["Bank"].loc[hole] = np.nan
    config = universe.config
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=False,
    )
    rebuilt = build_universe(
        prices,
        _daily("2023-01-02", len(prices["Bank"]), 0.0, level=1000.0),
        calculator,
        config,
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    assert hole not in rebuilt.sectors["Bank"].frame.index
    assert rebuilt.sectors["Bank"].frame["close"].isna().sum() == 0


def test_standard_jdk_is_refused():
    config = WeatherConfig.for_timeframe("weekly")
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=True,
    )
    with pytest.raises(ValueError, match="Enhanced"):
        build_universe(
            {"Bank": _daily("2023-01-02", 40, 0.001)},
            _daily("2023-01-02", 40, 0.0),
            calculator,
            config,
            as_of=pd.Timestamp("2024-12-31"),
        )


def test_incomplete_weekly_bar_is_dropped():
    fridays = pd.date_range("2024-01-05", periods=8, freq="W-FRI")
    series = pd.Series(np.arange(8, dtype=float) + 10, index=fridays)
    open_week = pd.Timestamp("2024-02-28")  # Wednesday after the last Friday 2024-02-23
    # Last Friday of the constructed index:
    assert series.index[-1].day_name() == "Friday"
    kept = drop_incomplete_period(series, "weekly", series.index[-1] + pd.Timedelta(days=3))
    assert len(kept) == len(series)
    # A bar dated before that week's Friday close is incomplete.
    partial = pd.concat([series, pd.Series([99.0], index=[pd.Timestamp("2024-03-06")])])
    assert partial.index[-1].day_name() == "Wednesday"
    trimmed = drop_incomplete_period(partial, "weekly", pd.Timestamp("2024-03-06 12:00"))
    assert trimmed.index[-1] == series.index[-1]
    assert open_week.day_name() == "Wednesday"


def test_orientation_uses_excess_return_not_rs_ratio():
    config = WeatherConfig.for_timeframe("daily")
    scales = ScaleBook(momentum_limit=4.0, rs_low=98.0, rs_high=102.0, accel_limit=0.5)
    # High RS-Ratio and high momentum, but the sector is behind the benchmark.
    orientation, height, _ = shape_from_values(-0.04, 104.0, 106.0, config, scales)
    assert orientation == -1
    assert height < 0
    _, tall_height, _ = shape_from_values(0.03, 103.0, 100.0, config, scales)
    _, shallow_up, _ = shape_from_values(0.03, 100.2, 100.0, config, scales)
    _, deep_down, _ = shape_from_values(-0.03, 97.0, 100.0, config, scales)
    _, shallow_down, _ = shape_from_values(-0.03, 99.8, 100.0, config, scales)
    assert tall_height > shallow_up > 0
    assert deep_down < shallow_down < 0
    assert abs(deep_down) > abs(shallow_down)
    _, flat_height, _ = shape_from_values(0.001, 103.0, 110.0, config, scales)
    assert abs(flat_height) < 0.05


def test_width_follows_relative_strength_not_momentum():
    config = WeatherConfig.for_timeframe("daily")
    scales = ScaleBook(momentum_limit=4.0, rs_low=98.0, rs_high=102.0, accel_limit=0.5)
    _, _, wide = shape_from_values(0.02, 100.1, 103.0, config, scales)
    _, _, narrow = shape_from_values(0.02, 104.0, 97.0, config, scales)
    assert wide > narrow


def test_positions_stay_fixed_when_values_change():
    first = layout_positions(["Auto", "Bank", "Energy", "FMCG", "IT", "Metal", "Pharma", "Realty"])
    second = layout_positions(["Auto", "Bank", "Energy", "FMCG", "IT", "Metal", "Pharma", "Realty"])
    assert first == second
    assert first["Bank"] != first["Pharma"]
    rising, _, _, _ = _universe({"Bank": 0.002, "Pharma": -0.001, "Metal": 0.0004})
    shapes = shapes_for_date(rising)
    by_symbol = {shape.symbol: (shape.x, shape.y) for shape in shapes}
    assert by_symbol["Bank"] == layout_positions(["Bank", "Metal", "Pharma"])["Bank"]


def test_live_series_separate_height_width_and_colour():
    universe, _, _, _ = _universe({"Bank": 0.002, "Pharma": -0.0012, "Metal": 0.0002})
    shapes = {shape.symbol: shape for shape in shapes_for_date(universe)}
    assert shapes["Bank"].orientation == 1
    assert shapes["Bank"].height > 0
    assert shapes["Pharma"].orientation == -1
    assert shapes["Pharma"].height < 0
    assert abs(shapes["Bank"].height) != abs(shapes["Pharma"].height)
    figure = build_static_figure(universe)
    surfaces = [trace for trace in figure.data if trace.type == "surface"]
    assert len(surfaces) == 3
    bank_surface = next(trace for trace in surfaces if trace.name == "Bank")
    pharma_surface = next(trace for trace in surfaces if trace.name == "Pharma")
    assert float(np.nanmax(bank_surface.z)) > 0
    assert float(np.nanmin(pharma_surface.z)) < 0
    assert bank_surface.cmin == -universe.scales.accel_limit
    assert bank_surface.cmax == universe.scales.accel_limit
    assert "rolling baseline" in figure.layout.annotations[-1].text
    assert "percent outperformance" in figure.layout.annotations[-1].text


def test_scales_are_shared_across_the_window():
    universe, _, _, _ = _universe({"Bank": 0.001, "Metal": 0.0005})
    assert universe.scales.momentum_limit >= 0.45
    early = shapes_for_date(universe, universe.dates[0])
    late = shapes_for_date(universe, universe.dates[-1])
    assert early and late
    # Width uses the same RS clip. A reading of the clip edge maps to the same sigma.
    config = universe.config
    _, _, edge = shape_from_values(0.02, 101.0, universe.scales.rs_high, config, universe.scales)
    _, _, same_edge = shape_from_values(0.02, 90.0, universe.scales.rs_high, config, universe.scales)
    assert edge == pytest.approx(same_edge)
