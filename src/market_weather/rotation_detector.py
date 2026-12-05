"""Describe how a sector's relative strength is changing.

States are descriptions of the Enhanced readings. They are not trade signals.
Sentences are filled from the sector's own excess return, RS-Ratio change, and
RS acceleration. A sector is not given another sector's sentence.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from market_weather.terrain_generator import IslandShape
from market_weather.weather_calculator import WeatherUniverse


RS_MOVE = 0.05
ACCEL_MOVE = 0.02
LOSING_ACCEL = 0.08


@dataclass(frozen=True)
class RotationNote:
    symbol: str
    name: str
    state: str
    narrative: str


def classify_row(row: pd.Series) -> str:
    """One descriptive state. Earlier states win when two could fit."""
    rs = float(row["rs_ratio"])
    momentum = float(row["rs_momentum"])
    accel = float(row["rs_acceleration"]) if np.isfinite(row["rs_acceleration"]) else np.nan
    rs_change = float(row["rs_change"]) if np.isfinite(row["rs_change"]) else np.nan
    persistence = float(row["persistence"]) if np.isfinite(row["persistence"]) else 0.0
    rank_move = row.get("rank_change_lookback", np.nan)
    if not np.isfinite(rank_move):
        rank_move = row.get("rank_change", np.nan)

    losing = rs > 100.0 and np.isfinite(accel) and accel < -LOSING_ACCEL
    established = (
        rs > 100.0
        and momentum > 100.0
        and persistence >= 3
        and (not np.isfinite(accel) or accel >= -LOSING_ACCEL)
    )
    emerging = (
        np.isfinite(rs_change)
        and rs_change > RS_MOVE
        and np.isfinite(accel)
        and accel > ACCEL_MOVE
        and momentum > 100.0
    )
    recovering = (
        rs < 100.0
        and momentum <= 100.0
        and np.isfinite(accel)
        and accel > ACCEL_MOVE
        and np.isfinite(rs_change)
        and rs_change > -RS_MOVE
    )
    deteriorating = (
        np.isfinite(rs_change)
        and rs_change < -RS_MOVE
        and momentum < 100.0
        and np.isfinite(rank_move)
        and float(rank_move) < 0
    )
    if losing:
        return "Losing Momentum"
    if established:
        return "Established Strength"
    if emerging:
        return "Emerging Strength"
    if recovering:
        return "Recovering"
    if deteriorating:
        return "Deteriorating Strength"
    return "Neutral/Transitioning"


def narrate(
    name: str,
    row: pd.Series,
    benchmark_name: str,
    previous_excess: float,
    excess_neutral: float,
) -> str:
    """One sentence from this sector's readings."""
    excess = float(row["excess_return"])
    if np.isfinite(previous_excess) and previous_excess < -excess_neutral and excess > excess_neutral:
        crossed = f" {name} has moved from underperformance to outperformance against {benchmark_name}."
    elif np.isfinite(previous_excess) and previous_excess > excess_neutral and excess < -excess_neutral:
        crossed = f" {name} has moved from outperformance to underperformance against {benchmark_name}."
    else:
        crossed = ""
    if excess > excess_neutral:
        stance = f"{name} is ahead of {benchmark_name} by {excess * 100:.1f}%"
    elif excess < -excess_neutral:
        stance = f"{name} is behind {benchmark_name} by {abs(excess) * 100:.1f}%"
    else:
        stance = f"{name} is in line with {benchmark_name}"
    accel = float(row["rs_acceleration"]) if np.isfinite(row["rs_acceleration"]) else np.nan
    if not np.isfinite(accel) or abs(accel) < ACCEL_MOVE:
        pace = "its relative momentum is steady"
    elif accel > 0:
        pace = "its relative momentum is accelerating"
    else:
        pace = "its relative momentum is decelerating"
    rs_change = float(row["rs_change"]) if np.isfinite(row["rs_change"]) else np.nan
    if np.isfinite(rs_change) and rs_change > RS_MOVE:
        strength = "relative strength is rising"
    elif np.isfinite(rs_change) and rs_change < -RS_MOVE:
        strength = "relative strength is falling"
    else:
        strength = "relative strength is little changed"
    return (
        f"{stance}, {strength}, and {pace}. "
        f"RS-Momentum is {float(row['rs_momentum']):.1f}.{crossed}"
    )


def notes_for_date(universe: WeatherUniverse, when: pd.Timestamp) -> list[RotationNote]:
    dates = list(universe.dates)
    when = pd.Timestamp(when)
    previous = None
    if when in dates:
        position = dates.index(when)
        if position > 0:
            previous = dates[position - 1]
    notes = []
    for symbol, history in universe.sectors.items():
        if when not in history.frame.index:
            continue
        row = history.frame.loc[when]
        if not np.isfinite(row["excess_return"]) or not np.isfinite(row["rs_ratio"]):
            continue
        previous_excess = np.nan
        if previous is not None and previous in history.frame.index:
            previous_excess = float(history.frame.at[previous, "excess_return"])
        state = classify_row(row)
        text = narrate(
            history.name,
            row,
            universe.benchmark_name,
            previous_excess,
            universe.config.excess_neutral,
        )
        notes.append(RotationNote(symbol=symbol, name=history.name, state=state, narrative=text))
    return notes


def headline(notes: list[RotationNote], shapes: list[IslandShape]) -> str:
    """Short line for the rotation card, chosen from the current states."""
    emerging = [note for note in notes if note.state == "Emerging Strength"]
    if len(emerging) >= 2:
        return f"{emerging[0].name} and {emerging[1].name} are gaining"
    if len(emerging) == 1:
        return f"{emerging[0].name} is emerging"
    losing = [note for note in notes if note.state == "Losing Momentum"]
    if losing:
        return f"{losing[0].name} is losing momentum"
    leaders = [shape for shape in shapes if np.isfinite(shape.rank) and int(shape.rank) == 1]
    if leaders:
        return f"{leaders[0].name} in the lead"
    if notes:
        return notes[0].narrative.split(".")[0]
    return "No clear rotation"
