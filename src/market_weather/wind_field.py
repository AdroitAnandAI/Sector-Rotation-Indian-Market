"""Directional wind around each fixed island.

Wind is a picture of Enhanced RS-Momentum, not geography.

* Above 100, arrows travel counterclockwise when seen from above.
* Below 100, arrows travel clockwise.
* Within the neutral band around 100, the air is calm and the arrows stay put.
* How far an arrow moves each frame follows the distance from 100.
* Brighter arrows mean RS-Momentum is accelerating. Dimmer arrows mean it is slowing.

Paths are fully determined by the readings and the frame index. There is no random draw.
"""

from __future__ import annotations

import numpy as np

from market_weather.terrain_generator import IslandShape
from market_weather.weather_calculator import ScaleBook, WeatherConfig


LANES = (1.45, 2.05, 2.65)
PARTICLES_PER_LANE = 4
MAX_STEP = 0.42  # radians per frame at the momentum clip


def signed_step(momentum: float, scales: ScaleBook, config: WeatherConfig) -> float:
    """Radians advanced by one frame. Positive is counterclockwise."""
    if not np.isfinite(momentum):
        return 0.0
    deviation = float(momentum) - 100.0
    if abs(deviation) <= config.momentum_neutral:
        return 0.0
    magnitude = min(abs(deviation) / scales.momentum_limit, 1.0)
    return float(np.sign(deviation) * magnitude * MAX_STEP)


def glow_opacity(acceleration: float, scales: ScaleBook) -> float:
    """Stronger positive acceleration is brighter. Deceleration stays dim."""
    if not np.isfinite(acceleration) or scales.accel_limit <= 0:
        return 0.4
    signed = float(np.clip(acceleration / scales.accel_limit, -1.0, 1.0))
    return 0.22 + 0.73 * (signed + 1.0) / 2.0


def wind_color(acceleration: float, scales: ScaleBook) -> str:
    opacity = glow_opacity(acceleration, scales)
    if not np.isfinite(acceleration) or acceleration >= 0:
        red, green, blue = 186, 230, 253
    else:
        red, green, blue = 56, 189, 248
    return f"rgba({red},{green},{blue},{opacity:.3f})"


def island_wind(
    shape: IslandShape,
    scales: ScaleBook,
    config: WeatherConfig,
    frame: int,
) -> dict:
    """Arrow segments for one island at one motion frame."""
    step = signed_step(shape.rs_momentum, scales, config)
    opacity = glow_opacity(shape.acceleration, scales)
    width = 3.0 + 7.0 * min(abs(step) / MAX_STEP, 1.0)
    xs: list[float | None] = []
    ys: list[float | None] = []
    zs: list[float | None] = []
    for lane, multiple in enumerate(LANES):
        radius = shape.sigma * multiple
        for particle in range(PARTICLES_PER_LANE):
            base = 2.0 * np.pi * ((particle / PARTICLES_PER_LANE) + lane * 0.13)
            angle = base + step * int(frame)
            direction = 1.0 if step > 0 else -1.0 if step < 0 else 1.0
            tangent_x = -np.sin(angle) * direction
            tangent_y = np.cos(angle) * direction
            head_x = shape.x + radius * np.cos(angle)
            head_y = shape.y + radius * np.sin(angle)
            length = 0.18 + 0.34 * min(abs(step) / MAX_STEP, 1.0)
            xs.extend([head_x - tangent_x * length, head_x, None])
            ys.extend([head_y - tangent_y * length, head_y, None])
            zs.extend([0.07, 0.07, None])
    return {
        "x": xs,
        "y": ys,
        "z": zs,
        "color": wind_color(shape.acceleration, scales),
        "width": width,
        "opacity": opacity,
        "step": step,
    }
