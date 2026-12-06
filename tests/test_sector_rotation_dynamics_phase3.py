"""Phase 3: trails follow completed observations and arrows follow the latest step."""

from __future__ import annotations

import pandas as pd

from sector_rotation_dynamics.scene_model import build_sector_rotation_scene, build_scene
from sector_rotation_dynamics.scene_view import scene_html
from index_calculator import IndexCalculator
from sector_history import HistoryConfig, build_universe
import numpy as np


def test_heading_points_along_the_latest_world_step():
    track = {
        "symbol": "A",
        "name": "Alpha",
        "color": "#22d3ee",
        "samples": [
            {"date": "01 Jan 2024", "x": 100, "y": 100, "z": 100},
            {"date": "08 Jan 2024", "x": 103, "y": 100, "z": 100},
            {"date": "15 Jan 2024", "x": 103, "y": 103, "z": 100},
        ],
    }
    scene = build_scene([track], share_acceleration_scale=True)
    frames = scene["frames"]
    assert frames[0]["sectors"][0]["heading"] is None
    assert frames[0]["sectors"][0]["change"] is None
    right = frames[1]["sectors"][0]
    assert right["heading"]["x"] > 0
    assert abs(right["heading"]["y"]) < 1e-6
    assert right["wx"] > frames[0]["sectors"][0]["wx"]
    deeper = frames[2]["sectors"][0]
    assert deeper["heading"]["z"] < 0
    assert deeper["wz"] < frames[1]["sectors"][0]["wz"]
    assert [frame["date"] for frame in frames] == ["01 Jan 2024", "08 Jan 2024", "15 Jan 2024"]


def test_live_trail_is_the_existing_series_in_time_order():
    idx = pd.bdate_range("2023-01-02", periods=180)
    close = 100 * np.cumprod(np.repeat(1.0012, 180))
    close[0] = 100
    prices = {"Bank": pd.Series(close, index=idx)}
    benchmark = pd.Series(1000.0, index=idx)
    config = HistoryConfig.for_timeframe("daily")
    calculator = IndexCalculator(ema_roc_span=config.ema_roc_span, roc_shift=config.roc_shift)
    universe = build_universe(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank"},
        as_of=pd.Timestamp("2024-12-31 18:00"),
    )
    scene = build_sector_rotation_scene(universe)
    readings = []
    for frame in scene["frames"]:
        sector = frame["sectors"][0]
        readings.append((sector["x"], sector["y"], sector["z"]))
        if frame["index"] == 0:
            assert sector["heading"] is None
        elif sector["heading"] is not None:
            previous = scene["frames"][frame["index"] - 1]["sectors"][0]
            assert sector["heading"]["x"] * (sector["wx"] - previous["wx"]) >= -1e-9
    bank = universe.sectors["Bank"].frame
    for frame, (performance, velocity, acceleration) in zip(scene["frames"], readings):
        row = bank.loc[pd.Timestamp(frame["date"])]
        assert performance == float(row["performance_index"])
        assert velocity == float(row["velocity_index"])
        assert acceleration == 100 + float(row["acceleration_change"])
    assert len(readings) == len(scene["frames"])
    assert len(readings) >= 2


def test_page_draws_fading_trails_arrows_and_smooth_steps():
    html = scene_html(build_scene(
        [
            {
                "symbol": "A",
                "name": "Alpha",
                "color": "#22d3ee",
                "samples": [
                    {"date": "", "x": 99, "y": 99, "z": 99},
                    {"date": "", "x": 102, "y": 101, "z": 103},
                ],
            }
        ],
        share_acceleration_scale=True,
    ))
    assert "makeArrow" in html
    assert "makeRocket" not in html
    assert "ux * shaftLen" in html
    assert "series[i0 - 1]" in html
    assert "shaftPivot" not in html
    assert "i0 - tailCount + 1" in html
    assert "tail_count" in html
    assert "MeshBasicMaterial" in html
    assert "LineDashedMaterial" in html
    assert 'id="legend"' in html
    assert 'id="topn"' in html
    assert "trailOff" in html
    assert "setDrawRange" in html
    assert "smoothstep" in html
    assert "vertexColors" in html
    assert "Performance Index" in html
    counted = build_scene(
        [
            {
                "symbol": "A",
                "name": "Alpha",
                "color": "#22d3ee",
                "samples": [
                    {"date": "", "x": 99, "y": 99, "z": 99},
                    {"date": "", "x": 100, "y": 100, "z": 100},
                    {"date": "", "x": 102, "y": 101, "z": 103},
                ],
            }
        ],
        share_acceleration_scale=True,
    )
    counted["tail_count"] = 3
    assert '"tail_count":3' in scene_html(counted)
