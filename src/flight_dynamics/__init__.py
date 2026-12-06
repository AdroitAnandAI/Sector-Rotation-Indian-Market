"""Financial Flight Dynamics: a benchmark-centred 3D landscape.

Performance, Momentum, and Acceleration come from the existing calculations.
This package only places those readings in the scene.
"""

from flight_dynamics.regions import REGIONS, classify_region
from flight_dynamics.scene_model import build_scene, demo_scene

__all__ = [
    "REGIONS",
    "build_scene",
    "classify_region",
    "demo_scene",
]
