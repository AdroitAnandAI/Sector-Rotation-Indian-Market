"""Sector Rotation Dynamics: a benchmark-centred 3D landscape.

Performance, Velocity, and Acceleration come from the existing calculations.
This package only places those readings in the scene.
"""

from sector_rotation_dynamics.regions import REGIONS, classify_region
from sector_rotation_dynamics.scene_model import build_scene, demo_scene

__all__ = [
    "REGIONS",
    "build_scene",
    "classify_region",
    "demo_scene",
]
