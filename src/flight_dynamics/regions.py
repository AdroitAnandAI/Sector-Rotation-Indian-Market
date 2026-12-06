"""Eight regions formed by the three benchmark planes at 100."""

from __future__ import annotations

from dataclasses import dataclass


PLANE_EPS = 1e-9


@dataclass(frozen=True)
class Region:
    region_id: str
    name: str
    signs: tuple[int, int, int]
    color: str
    summary: str
    detail: str


REGIONS: tuple[Region, ...] = (
    Region("P1", "Full Throttle", (1, 1, 1), "#34d399", "Strong on all three", "Strong performance, momentum and acceleration"),
    Region(
        "P2",
        "Building Strength",
        (-1, 1, 1),
        "#22d3ee",
        "Below the benchmark, turning up",
        "Below the benchmark, with momentum and acceleration improving",
    ),
    Region(
        "P3",
        "Early Recovery",
        (-1, -1, 1),
        "#2dd4bf",
        "Weak, with acceleration improving",
        "Weak performance and momentum, but acceleration is improving",
    ),
    Region(
        "P4",
        "Momentum Rebuilding",
        (1, -1, 1),
        "#facc15",
        "Above the benchmark, acceleration improving",
        "Above-benchmark performance with improving acceleration",
    ),
    Region(
        "P5",
        "Losing Steam",
        (1, 1, -1),
        "#fb7185",
        "Strong, but acceleration is fading",
        "Strong performance and momentum, but acceleration is weakening",
    ),
    Region(
        "P6",
        "Under Pressure",
        (-1, -1, -1),
        "#8b5cf6",
        "Weak on all three",
        "Weak performance, momentum and acceleration",
    ),
    Region(
        "P7",
        "Recovery Slowing",
        (-1, 1, -1),
        "#818cf8",
        "Momentum up, acceleration still weak",
        "Momentum is improving, but acceleration remains weak",
    ),
    Region(
        "P8",
        "Weakening Trend",
        (1, -1, -1),
        "#e879f9",
        "Above the benchmark, trend deteriorating",
        "Above-benchmark performance, but momentum and acceleration are deteriorating",
    ),
)

_BY_SIGNS = {region.signs: region for region in REGIONS}


def axis_sign(value: float, benchmark: float = 100.0) -> int:
    """1 above the benchmark, -1 below, 0 on the plane."""
    delta = float(value) - benchmark
    if abs(delta) <= PLANE_EPS:
        return 0
    return 1 if delta > 0 else -1


def classify_region(performance: float, momentum: float, acceleration: float) -> Region | None:
    """Return the region when all three signs are unambiguous.

    A coordinate sitting on 100 belongs to a benchmark plane, not to a region.
    """
    signs = (
        axis_sign(performance),
        axis_sign(momentum),
        axis_sign(acceleration),
    )
    if 0 in signs:
        return None
    return _BY_SIGNS[signs]


def plane_note(performance: float, momentum: float, acceleration: float) -> str:
    """Name the benchmark planes a point is sitting on."""
    sitting = []
    if axis_sign(performance) == 0:
        sitting.append("Performance Index")
    if axis_sign(momentum) == 0:
        sitting.append("Momentum Index")
    if axis_sign(acceleration) == 0:
        sitting.append("Acceleration Index")
    if not sitting:
        return ""
    if len(sitting) == 1:
        return f"On the {sitting[0]} benchmark plane"
    if len(sitting) == 2:
        return f"On the {sitting[0]} and {sitting[1]} benchmark planes"
    return "At the benchmark intersection"
