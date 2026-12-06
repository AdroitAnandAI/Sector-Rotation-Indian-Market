"""Phase 1: static cube, benchmark planes, eight regions, and sector placement."""

from __future__ import annotations

import pytest

from flight_dynamics.regions import REGIONS, classify_region, plane_note
from flight_dynamics.scene_model import (
    build_scene,
    demo_scene,
    position_score,
    rank_table,
    symmetric_limits,
    to_world,
)
from flight_dynamics.scene_view import scene_html


def test_eight_regions_cover_every_sign_combination():
    signs = {region.signs for region in REGIONS}
    assert len(REGIONS) == 8
    assert len(signs) == 8
    for performance in (1, -1):
        for momentum in (1, -1):
            for acceleration in (1, -1):
                assert (performance, momentum, acceleration) in signs


def test_each_octant_has_the_specified_name():
    expected = {
        (1, 1, 1): "Full Throttle",
        (-1, 1, 1): "Building Strength",
        (-1, -1, 1): "Early Recovery",
        (1, -1, 1): "Momentum Rebuilding",
        (1, 1, -1): "Losing Steam",
        (-1, -1, -1): "Under Pressure",
        (-1, 1, -1): "Recovery Slowing",
        (1, -1, -1): "Weakening Trend",
    }
    for signs, name in expected.items():
        region = classify_region(100 + signs[0], 100 + signs[1], 100 + signs[2])
        assert region is not None
        assert region.name == name
        assert region.region_id[0] == "P"


def test_a_coordinate_on_100_is_a_plane_not_a_region():
    assert classify_region(100, 101, 101) is None
    assert classify_region(101, 100, 99) is None
    assert classify_region(101, 99, 100) is None
    assert classify_region(100, 100, 100) is None
    assert plane_note(100, 104, 101) == "On the Performance Index benchmark plane"
    assert plane_note(100, 100, 100) == "At the benchmark intersection"


def test_position_score_is_the_equal_weight_distance_from_100():
    assert position_score(103, 101, 99) == pytest.approx((3 + 1 - 1) / 3)


def test_ties_share_the_top_rank():
    table = rank_table({"A": 1.0, "B": 1.0, "C": 0.2})
    assert table["A"] == (1, True)
    assert table["B"] == (1, True)
    assert table["C"][0] == 3
    assert table["C"][1] is False


def test_preferred_window_is_96_to_104_and_grows_to_fit():
    low, high = symmetric_limits([97, 103], 4)
    assert low == pytest.approx(96)
    assert high == pytest.approx(104)
    low, high = symmetric_limits([100, 106], 4)
    assert high >= 106
    assert low == pytest.approx(100 - (high - 100))
    assert low < 100 < high


def test_world_axes_match_the_reference_orientation():
    assert to_world(0, 0, 0) == (0, 0, 0)
    assert to_world(1, 0, 0)[0] > 0
    assert to_world(0, 1, 0)[2] < 0
    assert to_world(0, 0, 1)[1] > 0


def test_demo_landscape_places_sectors_and_names_the_leader():
    scene = demo_scene()
    assert scene["title"] == "The Financial Flight Dynamics"
    assert len(scene["regions"]) == 8
    assert scene["benchmark_point"] == [0.0, 0.0, 0.0]
    frame = scene["frames"][0]
    assert frame["clock"] == "t = 0"
    assert frame["top"]["label"] == "Tech"
    assert frame["top"]["tie"] is False
    by_symbol = {sector["symbol"]: sector for sector in frame["sectors"]}
    assert by_symbol["TECH"]["region_id"] == "P1"
    assert by_symbol["PHARMA"]["region_id"] == "P3"
    assert by_symbol["AUTO"]["region_id"] == "P6"
    assert by_symbol["ENERGY"]["region_id"] == "P8"
    assert by_symbol["TECH"]["wx"] > 0
    assert by_symbol["TECH"]["wy"] > by_symbol["ENERGY"]["wy"]
    assert by_symbol["TECH"]["wz"] < by_symbol["ENERGY"]["wz"]
    assert by_symbol["TECH"]["score"] == max(sector["score"] for sector in frame["sectors"])
    for region in scene["regions"]:
        performance, momentum, acceleration = region["signs"]
        assert region["wx"] * performance > 0
        assert region["wy"] * acceleration > 0
        assert region["wz"] * momentum < 0
    for key in ("x", "y", "z"):
        axis = scene["axes"][key]
        assert axis["low"] == pytest.approx(96)
        assert axis["high"] == pytest.approx(104)
        assert any(tick["emphasize"] and tick["value"] == 100 for tick in axis["ticks"])


def test_the_benchmark_point_sits_at_the_origin():
    scene = build_scene(
        [
            {
                "symbol": "FLAT",
                "name": "Flat",
                "color": "#ffffff",
                "samples": [{"date": "", "x": 100, "y": 100, "z": 100}],
            }
        ],
        share_acceleration_scale=True,
    )
    sector = scene["frames"][0]["sectors"][0]
    assert sector["wx"] == 0
    assert sector["wy"] == 0
    assert sector["wz"] == 0
    assert sector["region_id"] is None
    assert sector["plane_note"] == "At the benchmark intersection"


def test_static_page_carries_the_reference_chrome():
    html = scene_html(demo_scene())
    for name in (
        "Full Throttle",
        "Building Strength",
        "Early Recovery",
        "Momentum Rebuilding",
        "Losing Steam",
        "Under Pressure",
        "Recovery Slowing",
        "Weakening Trend",
        "Performance Index",
        "Momentum Index",
        "Acceleration Index",
        "Top performers",
        "Emerging",
        "The Financial Flight Dynamics",
    ):
        assert name in html
    assert "pointermove" in html
    assert "Reset view" in html
    assert "Relative Strength" not in html
    assert "RS-Ratio" not in html
    assert "RS-Momentum" not in html
    assert "Leading" not in html
    assert "Lagging" not in html
