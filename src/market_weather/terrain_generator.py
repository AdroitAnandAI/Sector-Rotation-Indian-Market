"""Fixed-position mountain and reverse-mountain geometry.

X/Y is the sector's identity. Height sign is excess return versus the benchmark.
Height size is the magnitude of Enhanced RS-Momentum away from 100. Footprint
width is Enhanced RS-Ratio. Colour is applied later from RS acceleration.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from market_weather.weather_calculator import (
    ScaleBook,
    WeatherConfig,
    WeatherUniverse,
    orientation_from_excess,
)


ELEVATION = 0.72
WIDTH_MIN = 0.82
WIDTH_MAX = 1.28
FLAT_HEIGHT = 0.035
SPACING = 5.1


@dataclass(frozen=True)
class IslandShape:
    symbol: str
    name: str
    x: float
    y: float
    height: float
    sigma: float
    orientation: int
    acceleration: float
    rs_ratio: float
    rs_momentum: float
    excess_return: float
    relative_price: float
    rank: float
    hover: str


def layout_positions(symbols: list[str]) -> dict[str, tuple[float, float]]:
    """Stable slots. Order is the symbol, never a financial rank."""
    ordered = list(symbols)
    n = len(ordered)
    if n == 0:
        return {}
    rows = _row_counts(n)
    cols = max(rows)
    positions = {}
    cursor = 0
    n_rows = len(rows)
    for r, count in enumerate(rows):
        y = ((n_rows - 1) / 2.0 - r) * SPACING * 0.92
        for c in range(count):
            x = (c - (count - 1) / 2.0) * SPACING
            positions[ordered[cursor]] = (float(x), float(y))
            cursor += 1
    return positions


def _row_counts(n: int) -> list[int]:
    if n <= 1:
        return [1]
    if n <= 4:
        side = 2
        return [min(side, n - i * side) for i in range((n + side - 1) // side)]
    if n <= 9:
        side = 3
    elif n <= 16:
        side = 4
    else:
        side = 5
    counts = []
    left = n
    while left > 0:
        take = min(side, left)
        counts.append(take)
        left -= take
    return counts


def shape_from_values(
    excess: float,
    rs_momentum: float,
    rs_ratio: float,
    config: WeatherConfig,
    scales: ScaleBook,
) -> tuple[int, float, float]:
    """Return orientation, signed height, and gaussian width."""
    orientation = orientation_from_excess(excess, config.excess_neutral)
    magnitude = abs(float(rs_momentum) - 100.0)
    amplitude = min(magnitude / scales.momentum_limit, 1.35)
    if orientation == 0:
        height = FLAT_HEIGHT
    else:
        height = orientation * amplitude * ELEVATION
    span = scales.rs_high - scales.rs_low
    if span <= 0:
        width_t = 0.5
    else:
        width_t = (float(rs_ratio) - scales.rs_low) / span
    width_t = float(np.clip(width_t, 0.0, 1.0))
    sigma = WIDTH_MIN + width_t * (WIDTH_MAX - WIDTH_MIN)
    return orientation, float(height), float(sigma)


def gaussian_mesh(
    cx: float,
    cy: float,
    height: float,
    sigma: float,
    resolution: int = 19,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Smooth island. Positive height rises. Negative height is a reverse mountain."""
    half = 2.0 * float(sigma)
    xs = np.linspace(cx - half, cx + half, int(resolution))
    ys = np.linspace(cy - half, cy + half, int(resolution))
    x_grid, y_grid = np.meshgrid(xs, ys)
    radius2 = (x_grid - cx) ** 2 + (y_grid - cy) ** 2
    z_grid = float(height) * np.exp(-radius2 / (2.0 * float(sigma) ** 2))
    return x_grid, y_grid, z_grid


def contour_rings(cx: float, cy: float, sigma: float, samples: int = 90) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Concentric rings on the ground plane around one island."""
    rings = []
    theta = np.linspace(0, 2 * np.pi, samples)
    for multiple in (1.25, 1.85, 2.45, 3.05):
        radius = float(sigma) * multiple
        rings.append(
            (
                cx + radius * np.cos(theta),
                cy + radius * np.sin(theta),
                np.full(samples, 0.02),
            )
        )
    return rings


def _hover(history_name: str, row: pd.Series, benchmark_name: str, orientation: int) -> str:
    stance = {1: "Outperforming", -1: "Underperforming", 0: "In line with"}[orientation]
    accel = row["rs_acceleration"]
    accel_txt = "n/a" if not np.isfinite(accel) else f"{accel:+.2f}"
    rank = row.get("rank", np.nan)
    rank_txt = "n/a" if not np.isfinite(rank) else str(int(rank))
    return (
        f"<b>{history_name}</b><br>"
        f"{stance} {benchmark_name}<br>"
        f"Excess return: {row['excess_return'] * 100:+.2f}%<br>"
        f"Relative price (close/benchmark): {row['relative_price']:.4f}<br>"
        f"RS-Ratio: {row['rs_ratio']:.2f}<br>"
        f"<span style='font-size:11px'>RS-Ratio 100 is its rolling baseline, not a percent return.</span><br>"
        f"RS-Momentum: {row['rs_momentum']:.2f}<br>"
        f"<span style='font-size:11px'>RS-Momentum 100 means no change in RS-Ratio, not a price return.</span><br>"
        f"RS acceleration: {accel_txt}<br>"
        f"RS-Ratio rank: {rank_txt}"
    )


def shapes_for_date(universe: WeatherUniverse, when: pd.Timestamp | None = None) -> list[IslandShape]:
    """Geometry for one completed date. Positions stay on the full symbol list."""
    if len(universe.dates) == 0:
        return []
    when = pd.Timestamp(universe.dates[-1] if when is None else when)
    positions = layout_positions(list(universe.sectors))
    shapes = []
    for symbol, history in universe.sectors.items():
        if when not in history.frame.index:
            continue
        row = history.frame.loc[when]
        needed = ["excess_return", "rs_ratio", "rs_momentum", "relative_price"]
        if any(not np.isfinite(row[col]) for col in needed):
            continue
        orientation, height, sigma = shape_from_values(
            float(row["excess_return"]),
            float(row["rs_momentum"]),
            float(row["rs_ratio"]),
            universe.config,
            universe.scales,
        )
        accel = float(row["rs_acceleration"]) if np.isfinite(row["rs_acceleration"]) else 0.0
        x_pos, y_pos = positions[symbol]
        shapes.append(
            IslandShape(
                symbol=symbol,
                name=history.name,
                x=x_pos,
                y=y_pos,
                height=height,
                sigma=sigma,
                orientation=orientation,
                acceleration=accel,
                rs_ratio=float(row["rs_ratio"]),
                rs_momentum=float(row["rs_momentum"]),
                excess_return=float(row["excess_return"]),
                relative_price=float(row["relative_price"]),
                rank=float(row["rank"]) if np.isfinite(row.get("rank", np.nan)) else float("nan"),
                hover=_hover(history.name, row, universe.benchmark_name, orientation),
            )
        )
    return shapes
