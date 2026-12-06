"""Scene records for the flight landscape.

World axes, as viewed from the default camera:

* Performance Index increases to the right.
* Momentum Index increases into the depth of the cube.
* Acceleration Index increases upward.

The point (100, 100, 100) is the origin. Ranges are symmetric around 100
and expand when a reading falls outside the preferred window.
"""

from __future__ import annotations

import math
from typing import Iterable

import numpy as np
import pandas as pd

from flight_dynamics.regions import REGIONS, classify_region, plane_note
from market_weather.weather_calculator import WeatherConfig, WeatherUniverse, build_universe
from rrg_calculator import RRGCalculator


CUBE_HALF = 5.0
BENCHMARK = 100.0
TIE_EPS = 1e-9

PALETTE = (
    "#00f0ff",
    "#ffe14a",
    "#ff3b6b",
    "#d07bff",
    "#5dff4a",
    "#4da6ff",
    "#ff4ad8",
    "#ff9f1a",
    "#2effc6",
    "#e4ff3d",
    "#ff6bff",
    "#7af6ff",
)


def acceleration_index(momentum_change: float) -> float:
    """Place the existing one-bar Momentum change on the benchmark origin.

    The change is not rescaled. 100 means the Momentum Index was unchanged.
    """
    return BENCHMARK + float(momentum_change)


def position_score(performance: float, momentum: float, acceleration: float) -> float:
    """Equal-weight distance from the benchmark on the three indices."""
    return (
        (float(performance) - BENCHMARK)
        + (float(momentum) - BENCHMARK)
        + (float(acceleration) - BENCHMARK)
    ) / 3.0


def rank_table(scores: dict[str, float]) -> dict[str, tuple[int, bool]]:
    """Competition rank. Equal scores share a rank and are marked as ties."""
    ordered = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    table: dict[str, tuple[int, bool]] = {}
    index = 0
    while index < len(ordered):
        end = index
        while end + 1 < len(ordered) and abs(ordered[end + 1][1] - ordered[index][1]) <= TIE_EPS:
            end += 1
        tied = end > index
        rank = index + 1
        for cursor in range(index, end + 1):
            table[ordered[cursor][0]] = (rank, tied)
        index = end + 1
    return table


def symmetric_limits(values: Iterable[float], preferred_half: float = 4.0) -> tuple[float, float]:
    """A window centred on 100. It grows when a value lies outside the preferred half-width."""
    clean = [float(value) for value in values if value is not None and math.isfinite(float(value))]
    half = float(preferred_half)
    if clean:
        half = max(half, max(abs(value - BENCHMARK) for value in clean) * 1.08)
    half = max(half, 0.05)
    return BENCHMARK - half, BENCHMARK + half


def nice_ticks(low: float, high: float, target: int = 6) -> list[float]:
    """Readable ticks that include the benchmark when it sits inside the window."""
    span = float(high) - float(low)
    if span <= 0:
        return [BENCHMARK]
    raw = span / max(2, int(target))
    exp = math.floor(math.log10(raw))
    pow10 = 10.0 ** exp
    step = pow10
    for mult in (1, 2, 2.5, 5, 10):
        if span / (mult * pow10) <= 8:
            step = mult * pow10
            break
    start = math.ceil((float(low) - 1e-8) / step) * step
    ticks: list[float] = []
    for n in range(24):
        value = start + n * step
        if value > float(high) + step * 0.01:
            break
        if value >= float(low) - step * 0.01:
            ticks.append(round(value, 6))
    if not any(abs(value - BENCHMARK) <= step * 0.05 for value in ticks):
        ticks.append(BENCHMARK)
        ticks.sort()
    return ticks


def normalize(value: float, low: float, high: float) -> float:
    """Map a window onto -1..1. The benchmark lands on 0 when the window is symmetric."""
    span = float(high) - float(low)
    if span == 0:
        return 0.0
    return (float(value) - float(low)) / span * 2.0 - 1.0


def to_world(nx: float, ny: float, nz: float, half: float = CUBE_HALF) -> tuple[float, float, float]:
    """Normalized financial coordinates to the scene.

    nx: Performance, right positive.
    ny: Momentum, depth positive (away from the default camera).
    nz: Acceleration, up positive.
    """
    return (float(nx) * half, float(nz) * half, -float(ny) * half)


def _format_tick(value: float, step: float) -> str:
    if step >= 1:
        return f"{value:.0f}" if abs(value - round(value)) < 1e-6 else f"{value:.1f}"
    if step >= 0.1:
        return f"{value:.1f}"
    return f"{value:.2f}"


def _axis_block(label: str, low: float, high: float, ticks: list[dict]) -> dict:
    return {
        "label": label,
        "low": round(low, 6),
        "high": round(high, 6),
        "benchmark": BENCHMARK,
        "ticks": ticks,
    }


def _placed_ticks(axis: str, low: float, high: float) -> list[dict]:
    values = nice_ticks(low, high)
    step = values[1] - values[0] if len(values) > 1 else 1.0
    placed = []
    for value in values:
        t = normalize(value, low, high)
        if axis == "x":
            wx, wy, wz = to_world(t, -1.0, -1.0)
            wy -= 0.32
            wz += 0.55
        elif axis == "y":
            wx, wy, wz = to_world(1.0, t, -1.0)
            wy -= 0.32
            wx += 0.7
        else:
            wx, wy, wz = to_world(-1.0, -1.0, t)
            wx -= 1.45
        placed.append(
            {
                "value": value,
                "text": _format_tick(value, step),
                "emphasize": abs(value - BENCHMARK) <= max(1e-6, step * 0.05),
                "wx": round(wx, 4),
                "wy": round(wy, 4),
                "wz": round(wz, 4),
            }
        )
    return placed


def _axis_title(axis: str, label: str) -> dict:
    if axis == "x":
        wx, wy, wz = to_world(0.0, -1.0, -1.0)
        wy -= 1.05
        wz += 0.85
    elif axis == "y":
        wx, wy, wz = to_world(1.15, 0.0, -1.0)
        wy -= 1.05
        wx += 0.9
    else:
        wx, wy, wz = to_world(-1.0, -1.0, 0.2)
        wx -= 2.35
    return {"text": label, "wx": round(wx, 4), "wy": round(wy, 4), "wz": round(wz, 4)}


def _region_records() -> list[dict]:
    records = []
    cell = CUBE_HALF * 0.92
    for region in REGIONS:
        sx, sy, sz = region.signs
        wx, wy, wz = to_world(sx * 0.5, sy * 0.5, sz * 0.5)
        records.append(
            {
                "id": region.region_id,
                "name": region.name,
                "signs": [sx, sy, sz],
                "color": region.color,
                "summary": region.summary,
                "detail": region.detail,
                "wx": round(wx, 4),
                "wy": round(wy, 4),
                "wz": round(wz, 4),
                "size": round(cell, 4),
            }
        )
    return records


def _sample_record(
    raw: dict,
    x_lim: tuple[float, float],
    y_lim: tuple[float, float],
    z_lim: tuple[float, float],
    rank: int,
    tied: bool,
) -> dict:
    performance = float(raw["x"])
    momentum = float(raw["y"])
    acceleration = float(raw["z"])
    region = classify_region(performance, momentum, acceleration)
    nx = normalize(performance, *x_lim)
    ny = normalize(momentum, *y_lim)
    nz = normalize(acceleration, *z_lim)
    wx, wy, wz = to_world(nx, ny, nz)
    change = raw.get("change")
    return {
        "x": performance,
        "y": momentum,
        "z": acceleration,
        "acceleration_change": None
        if raw.get("acceleration_change") is None
        else float(raw["acceleration_change"]),
        "nx": round(nx, 6),
        "ny": round(ny, 6),
        "nz": round(nz, 6),
        "wx": round(wx, 4),
        "wy": round(wy, 4),
        "wz": round(wz, 4),
        "region_id": None if region is None else region.region_id,
        "region_name": "Benchmark plane" if region is None else region.name,
        "plane_note": plane_note(performance, momentum, acceleration),
        "rank": int(rank),
        "tied": bool(tied),
        "score": position_score(performance, momentum, acceleration),
        "change": change,
    }


def _heading(previous: dict | None, current: dict) -> dict | None:
    """Unit direction of the latest step in world space. A still point has none."""
    if previous is None:
        return None
    dx = float(current["wx"]) - float(previous["wx"])
    dy = float(current["wy"]) - float(previous["wy"])
    dz = float(current["wz"]) - float(previous["wz"])
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-4:
        return None
    return {"x": dx / length, "y": dy / length, "z": dz / length, "length": length}


def build_scene(
    tracks: list[dict],
    *,
    benchmark: str = "Benchmark",
    timeframe: str = "",
    unit: str = "Step",
    share_acceleration_scale: bool = False,
    clock_prefix: str = "t",
) -> dict:
    """Build frames from chronological samples.

    Each track is ``{symbol, name, color, samples: [{date, x, y, z}]}``.
    ``x``, ``y`` and ``z`` are the three indices. A missing date is not invented.
    """
    if not tracks or any(not track.get("samples") for track in tracks):
        raise ValueError("Each sector needs at least one observation")
    length = len(tracks[0]["samples"])
    if any(len(track["samples"]) != length for track in tracks):
        raise ValueError("Sector histories must share the same observations")

    performances = [float(sample["x"]) for track in tracks for sample in track["samples"]]
    momenta = [float(sample["y"]) for track in tracks for sample in track["samples"]]
    accelerations = [float(sample["z"]) for track in tracks for sample in track["samples"]]
    if share_acceleration_scale:
        low, high = symmetric_limits(performances + momenta + accelerations, 4.0)
        x_lim = y_lim = z_lim = (low, high)
    else:
        x_lim = y_lim = symmetric_limits(performances + momenta, 4.0)
        z_dev = max(abs(value - BENCHMARK) for value in accelerations)
        z_lim = symmetric_limits(accelerations, max(0.45, z_dev))

    frames = []
    for index in range(length):
        scores = {}
        raw_rows = []
        for track in tracks:
            sample = track["samples"][index]
            previous = track["samples"][index - 1] if index else None
            change = None
            if previous is not None:
                change = {
                    "x": float(sample["x"]) - float(previous["x"]),
                    "y": float(sample["y"]) - float(previous["y"]),
                    "z": float(sample["z"]) - float(previous["z"]),
                }
            raw_rows.append((track, {**sample, "change": change}))
            scores[track["symbol"]] = position_score(sample["x"], sample["y"], sample["z"])
        ranks = rank_table(scores)
        sectors = []
        for track, raw in raw_rows:
            rank, tied = ranks[track["symbol"]]
            sectors.append(
                {
                    "symbol": track["symbol"],
                    "name": track["name"],
                    "color": track["color"],
                    **_sample_record(raw, x_lim, y_lim, z_lim, rank, tied),
                }
            )
        previous_frame = frames[-1]["sectors"] if frames else []
        previous_by = {sector["symbol"]: sector for sector in previous_frame}
        for sector in sectors:
            sector["heading"] = _heading(previous_by.get(sector["symbol"]), sector)
        leaders = [sector for sector in sectors if sector["rank"] == 1]
        leaders.sort(key=lambda sector: sector["symbol"])
        date = str(raw_rows[0][1].get("date") or "")
        frames.append(
            {
                "index": index,
                "total": length,
                "date": date,
                "clock": f"{clock_prefix} = {index}",
                "label": f"{unit} {index + 1} / {length}",
                "top": {
                    "symbols": [sector["symbol"] for sector in leaders],
                    "names": [sector["name"] for sector in leaders],
                    "label": _top_label([sector["name"] for sector in leaders]),
                    "score": leaders[0]["score"] if leaders else None,
                    "tie": len(leaders) > 1,
                },
                "sectors": sectors,
            }
        )

    x_ticks = _placed_ticks("x", *x_lim)
    y_ticks = _placed_ticks("y", *y_lim)
    z_ticks = _placed_ticks("z", *z_lim)
    return {
        "title": "The Financial Flight Dynamics",
        "benchmark": benchmark,
        "timeframe": timeframe,
        "cube_half": CUBE_HALF,
        "benchmark_point": [0.0, 0.0, 0.0],
        "regions": _region_records(),
        "axes": {
            "x": {**_axis_block("Performance Index", *x_lim, x_ticks), "title": _axis_title("x", "Performance Index")},
            "y": {**_axis_block("Momentum Index", *y_lim, y_ticks), "title": _axis_title("y", "Momentum Index")},
            "z": {**_axis_block("Acceleration Index", *z_lim, z_ticks), "title": _axis_title("z", "Acceleration Index")},
        },
        "frames": frames,
    }


def _top_label(names: list[str]) -> str:
    if not names:
        return "None"
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} & {names[1]}"
    return ", ".join(names)


def _complete_dates(universe: WeatherUniverse) -> list[pd.Timestamp]:
    """Dates where every sector already has all three readings. Nothing is filled in."""
    columns = ("rs_ratio", "rs_momentum", "rs_acceleration")
    kept = []
    for date in universe.dates:
        ready = True
        for history in universe.sectors.values():
            if date not in history.frame.index:
                ready = False
                break
            row = history.frame.loc[date]
            if any(not np.isfinite(row[column]) for column in columns):
                ready = False
                break
        if ready:
            kept.append(pd.Timestamp(date))
    return kept


def build_flight_scene(universe: WeatherUniverse) -> dict:
    """Place an existing universe in the cube.

    Performance and Momentum are the series already stored on the universe.
    Acceleration is that momentum series' existing one-bar change, placed so
    a zero change sits at 100. None of those calculations are repeated here.
    """
    dates = _complete_dates(universe)
    if not dates:
        raise ValueError("No completed date has all three indices for every sector")
    tracks = []
    for index, (symbol, history) in enumerate(universe.sectors.items()):
        samples = []
        for date in dates:
            row = history.frame.loc[date]
            change = float(row["rs_acceleration"])
            samples.append(
                {
                    "date": pd.Timestamp(date).strftime("%d %b %Y"),
                    "x": float(row["rs_ratio"]),
                    "y": float(row["rs_momentum"]),
                    "z": acceleration_index(change),
                    "acceleration_change": change,
                }
            )
        tracks.append(
            {
                "symbol": symbol,
                "name": history.name,
                "color": PALETTE[index % len(PALETTE)],
                "samples": samples,
            }
        )
    unit = {"daily": "Day", "weekly": "Week", "monthly": "Month"}.get(universe.config.timeframe, "Period")
    return build_scene(
        tracks,
        benchmark=universe.benchmark_name,
        timeframe=universe.config.timeframe,
        unit=unit,
        share_acceleration_scale=False,
    )


def scene_from_prices(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    calculator: RRGCalculator,
    config: WeatherConfig,
    benchmark_name: str = "NIFTY",
    names: dict[str, str] | None = None,
    as_of: pd.Timestamp | None = None,
) -> dict:
    """Run the existing universe builder, then place it. Standard JDK is refused."""
    if getattr(calculator, "use_standard_jdk", False):
        raise ValueError("Financial Flight Dynamics uses the Enhanced calculation only")
    universe = build_universe(
        prices,
        benchmark,
        calculator,
        config,
        benchmark_name=benchmark_name,
        names=names,
        as_of=as_of,
    )
    return build_flight_scene(universe)


def demo_scene() -> dict:
    """Static reference layout used to check the cube before live data is attached."""
    rows = {
        "TECH": ("Tech", "#22d3ee", (103.2, 103.4, 103.1)),
        "FIN": ("Financials", "#fbbf24", (100.4, 101.1, 101.4)),
        "PHARMA": ("Pharma", "#c084fc", (98.2, 99.1, 101.6)),
        "AUTO": ("Auto", "#4ade80", (99.4, 98.8, 98.6)),
        "ENERGY": ("Energy", "#f87171", (102.6, 98.4, 97.9)),
    }
    tracks = []
    for symbol, (name, color, coords) in rows.items():
        performance, momentum, acceleration = coords
        tracks.append(
            {
                "symbol": symbol,
                "name": name,
                "color": color,
                "samples": [
                    {
                        "date": "",
                        "x": performance,
                        "y": momentum,
                        "z": acceleration,
                        "acceleration_change": acceleration - BENCHMARK,
                    }
                ],
            }
        )
    return build_scene(
        tracks,
        benchmark="Benchmark",
        timeframe="",
        unit="Step",
        share_acceleration_scale=True,
        clock_prefix="t",
    )
