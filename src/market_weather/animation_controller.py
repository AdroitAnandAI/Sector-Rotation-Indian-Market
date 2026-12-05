"""Historical playback. Each step shows one completed date.

Substeps repeat that date's terrain and financial text while the wind phase
advances, so the arrows move without inventing prices between dates.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from market_weather.rotation_detector import RotationNote, headline, notes_for_date
from market_weather.terrain_generator import IslandShape, shapes_for_date
from market_weather.weather_calculator import WeatherUniverse


@dataclass(frozen=True)
class PlaybackStep:
    date: pd.Timestamp
    date_index: int
    substep: int
    phase: int
    shapes: tuple[IslandShape, ...]
    notes: tuple[RotationNote, ...]
    headline: str

    @property
    def name(self) -> str:
        return f"{self.date_index}-{self.substep}"


def playback_steps(universe: WeatherUniverse, substeps: int = 3) -> list[PlaybackStep]:
    """One group of steps per completed date, in time order."""
    substeps = max(1, int(substeps))
    steps: list[PlaybackStep] = []
    for date_index, date in enumerate(universe.dates):
        shapes = tuple(shapes_for_date(universe, date))
        notes = tuple(notes_for_date(universe, date))
        card = headline(list(notes), list(shapes))
        for substep in range(substeps):
            steps.append(
                PlaybackStep(
                    date=pd.Timestamp(date),
                    date_index=date_index,
                    substep=substep,
                    phase=date_index * substeps + substep,
                    shapes=shapes,
                    notes=notes,
                    headline=card,
                )
            )
    return steps
