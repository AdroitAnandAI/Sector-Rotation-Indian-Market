"""Phase 2: the cube uses the existing series, unchanged."""

from __future__ import annotations

import inspect

import numpy as np
import pandas as pd
import pytest

from flight_dynamics.scene_model import (
    CUBE_HALF,
    acceleration_index,
    build_flight_scene,
    build_scene,
    position_score,
    scene_from_prices,
)
from market_weather.weather_calculator import WeatherConfig, build_universe, rs_acceleration
from rrg_calculator import RRGCalculator


def _prices(steps: dict[str, float], n: int = 180):
    idx = pd.bdate_range("2023-01-02", periods=n)

    def series(step, level=100.0):
        close = level * np.cumprod(np.repeat(1.0 + step, n))
        close[0] = level
        return pd.Series(close, index=idx)

    config = WeatherConfig.for_timeframe("daily")
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=False,
    )
    prices = {name: series(step) for name, step in steps.items()}
    benchmark = series(0.0004, level=1000.0)
    return prices, benchmark, calculator, config


def test_existing_formulas_are_still_the_ones_this_view_reads():
    rs_source = inspect.getsource(RRGCalculator.calculate_rs)
    momentum_source = inspect.getsource(RRGCalculator.calculate_momentum)
    assert "100 * ema_rs / ema_rs_mean.replace(0, np.nan)" in rs_source
    assert "rs_momentum = 100 + 100 * ema_roc" in momentum_source
    assert inspect.getsource(rs_acceleration).strip().endswith(
        "return bar_change(momentum, gap_limit_days)"
    )


def test_acceleration_index_is_the_existing_change_at_the_benchmark_origin():
    assert acceleration_index(0) == 100
    assert acceleration_index(0.4) == pytest.approx(100.4)
    assert acceleration_index(-0.25) == pytest.approx(99.75)


def test_coordinates_match_the_calculator_on_every_completed_date():
    prices, benchmark, calculator, config = _prices({"Bank": 0.0016, "Metal": -0.0007})
    universe = build_universe(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank", "Metal": "Metal"},
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    scene = build_flight_scene(universe)
    assert scene["frames"]
    assert scene["axes"]["x"]["benchmark"] == 100
    assert scene["axes"]["y"]["benchmark"] == 100
    assert scene["axes"]["z"]["benchmark"] == 100
    bank = universe.sectors["Bank"].frame
    for frame in scene["frames"]:
        stamp = pd.Timestamp(frame["date"])
        row = bank.loc[stamp]
        sector = next(item for item in frame["sectors"] if item["symbol"] == "Bank")
        assert sector["x"] == pytest.approx(float(row["rs_ratio"]))
        assert sector["y"] == pytest.approx(float(row["rs_momentum"]))
        assert sector["acceleration_change"] == pytest.approx(float(row["rs_acceleration"]))
        assert sector["z"] == pytest.approx(100 + float(row["rs_acceleration"]))
        assert sector["score"] == pytest.approx(position_score(sector["x"], sector["y"], sector["z"]))
        assert abs(sector["wx"]) <= CUBE_HALF
        assert abs(sector["wy"]) <= CUBE_HALF
        assert abs(sector["wz"]) <= CUBE_HALF
    dates = [pd.Timestamp(frame["date"]) for frame in scene["frames"]]
    assert dates == sorted(dates)
    assert dates[-1] <= universe.dates[-1]


def test_every_sign_combination_lands_in_its_region_and_100_does_not():
    specs = [
        ("P1", 101, 102, 103),
        ("P2", 98, 102, 103),
        ("P3", 98, 97, 103),
        ("P4", 103, 97, 102),
        ("P5", 103, 102, 97),
        ("P6", 97, 96, 95),
        ("P7", 97, 103, 96),
        ("P8", 104, 96, 95),
        ("PLANE", 100, 103, 97),
    ]
    tracks = [
        {
            "symbol": symbol,
            "name": symbol,
            "color": "#ffffff",
            "samples": [{"date": "01 Jan 2024", "x": x, "y": y, "z": z, "acceleration_change": z - 100}],
        }
        for symbol, x, y, z in specs
    ]
    scene = build_scene(tracks, share_acceleration_scale=True)
    by_symbol = {sector["symbol"]: sector for sector in scene["frames"][0]["sectors"]}
    for symbol, _, _, _ in specs[:8]:
        assert by_symbol[symbol]["region_id"] == symbol
    assert by_symbol["PLANE"]["region_id"] is None
    assert "Performance Index" in by_symbol["PLANE"]["plane_note"]
    assert by_symbol["P1"]["rank"] == 1
    assert by_symbol["P6"]["rank"] == 9
    assert scene["frames"][0]["top"]["symbols"] == ["P1"]
    assert all(abs(sector["nx"]) <= 1 and abs(sector["ny"]) <= 1 and abs(sector["nz"]) <= 1 for sector in by_symbol.values())


def test_rank_changes_with_the_date_and_does_not_read_ahead():
    tracks = [
        {
            "symbol": "A",
            "name": "Alpha",
            "color": "#22d3ee",
            "samples": [
                {"date": "01 Jan 2024", "x": 101, "y": 101, "z": 101},
                {"date": "08 Jan 2024", "x": 99, "y": 99, "z": 99},
            ],
        },
        {
            "symbol": "B",
            "name": "Beta",
            "color": "#fbbf24",
            "samples": [
                {"date": "01 Jan 2024", "x": 99, "y": 99, "z": 99},
                {"date": "08 Jan 2024", "x": 102, "y": 102, "z": 102},
            ],
        },
    ]
    scene = build_scene(tracks, share_acceleration_scale=True)
    first, second = scene["frames"]
    assert first["sectors"][0]["change"] is None
    assert {sector["symbol"]: sector["rank"] for sector in first["sectors"]}["A"] == 1
    assert {sector["symbol"]: sector["rank"] for sector in second["sectors"]}["B"] == 1
    beta = next(sector for sector in second["sectors"] if sector["symbol"] == "B")
    assert beta["change"] == {"x": 3.0, "y": 3.0, "z": 3.0}
    assert len(scene["frames"]) == 2


def test_standard_jdk_is_refused_before_any_scene_is_built():
    config = WeatherConfig.for_timeframe("weekly")
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=True,
    )
    with pytest.raises(ValueError, match="Enhanced"):
        scene_from_prices({}, pd.Series(dtype=float), calculator, config, "NIFTY", {})


def test_scene_from_prices_matches_build_flight_scene():
    prices, benchmark, calculator, config = _prices({"Bank": 0.0012, "Pharma": -0.0004})
    direct = scene_from_prices(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank", "Pharma": "Pharma"},
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    universe = build_universe(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank", "Pharma": "Pharma"},
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    assert direct["frames"][-1]["date"] == build_flight_scene(universe)["frames"][-1]["date"]
    assert direct["frames"][-1]["top"]["symbols"] == build_flight_scene(universe)["frames"][-1]["top"]["symbols"]
