"""Phase 3: playback uses completed dates, and rotation text comes from those readings."""

from __future__ import annotations

import numpy as np
import pandas as pd

from market_weather.animation_controller import playback_steps
from market_weather.rotation_detector import classify_row, narrate
from market_weather.weather_calculator import WeatherConfig, build_universe
from market_weather.weather_visualizer import build_history_figure
from rrg_calculator import RRGCalculator


def _row(**overrides) -> pd.Series:
    base = dict(
        rs_ratio=100.0,
        rs_momentum=100.0,
        rs_acceleration=0.0,
        rs_change=0.0,
        persistence=1.0,
        rank_change=0.0,
        rank_change_lookback=0.0,
        excess_return=0.01,
    )
    base.update(overrides)
    return pd.Series(base)


def test_states_follow_the_readings():
    assert classify_row(_row(rs_ratio=104, rs_momentum=102, rs_acceleration=-0.4, persistence=5)) == "Losing Momentum"
    assert classify_row(_row(rs_ratio=104, rs_momentum=102, rs_acceleration=0.01, persistence=4, rs_change=0.2)) == "Established Strength"
    assert classify_row(_row(rs_ratio=99.4, rs_momentum=101.2, rs_acceleration=0.3, rs_change=0.4, persistence=1)) == "Emerging Strength"
    assert classify_row(_row(rs_ratio=97, rs_momentum=99.2, rs_acceleration=0.3, rs_change=0.01)) == "Recovering"
    assert classify_row(_row(rs_ratio=98, rs_momentum=97, rs_acceleration=-0.1, rs_change=-0.4, rank_change_lookback=-2)) == "Deteriorating Strength"
    assert classify_row(_row()) == "Neutral/Transitioning"


def test_narrative_uses_this_sectors_numbers():
    bank = _row(excess_return=0.034, rs_momentum=103.2, rs_acceleration=0.2, rs_change=0.3)
    pharma = _row(excess_return=-0.028, rs_momentum=97.4, rs_acceleration=-0.3, rs_change=-0.2)
    bank_text = narrate("Banking", bank, "NIFTY", previous_excess=0.02, excess_neutral=0.005)
    pharma_text = narrate("Pharma", pharma, "NIFTY", previous_excess=-0.01, excess_neutral=0.005)
    assert "Banking" in bank_text and "3.4%" in bank_text and "accelerating" in bank_text
    assert "Pharma" in pharma_text and "2.8%" in pharma_text and "decelerating" in pharma_text
    assert bank_text != pharma_text
    crossed = narrate("Auto", _row(excess_return=0.021), "NIFTY", previous_excess=-0.03, excess_neutral=0.005)
    assert "underperformance to outperformance" in crossed
    assert "Auto" in crossed


def test_playback_stays_on_completed_dates_and_shared_scales():
    idx = pd.date_range("2022-01-07", periods=150, freq="W-FRI")

    def path(early, late, switch=20):
        steps = np.array([early] * (150 - switch) + [late] * switch)
        return pd.Series(100 * np.cumprod(1 + steps), index=idx)

    config = WeatherConfig.for_timeframe("weekly", display_window=8)
    calculator = RRGCalculator(ema_roc_span=config.ema_roc_span, roc_shift=config.roc_shift, use_standard_jdk=False)
    universe = build_universe(
        {"Bank": path(0.0, 0.03), "Pharma": path(0.001, -0.02)},
        path(0.001, 0.001),
        calculator,
        config,
        benchmark_name="NIFTY",
        names={"Bank": "Bank", "Pharma": "Pharma"},
        as_of=pd.Timestamp("2026-01-01"),
    )
    steps = playback_steps(universe, substeps=2)
    assert [step.date for step in steps if step.substep == 0] == list(universe.dates)
    assert steps[-1].date <= pd.Timestamp("2026-01-01")
    bank = next(shape for shape in steps[0].shapes if shape.symbol == "Bank")
    stored = universe.sectors["Bank"].frame.at[steps[0].date, "rs_momentum"]
    assert bank.rs_momentum == stored
    assert steps[0].shapes == steps[1].shapes
    assert steps[0].phase != steps[1].phase
    early = {shape.symbol: shape.x for shape in steps[0].shapes}
    late = {shape.symbol: shape.x for shape in steps[-1].shapes}
    assert early == late
    again = playback_steps(universe, substeps=2)
    assert [step.headline for step in again] == [step.headline for step in steps]
    assert all(note.name in note.narrative for step in steps for note in step.notes)

    figure = build_history_figure(universe, substeps=2)
    assert len(figure.frames) == len(universe.dates) * 2
    first_bank = next(trace for trace in figure.frames[0].data if trace.name == "Bank")
    next_bank = next(trace for trace in figure.frames[1].data if trace.name == "Bank")
    assert np.allclose(first_bank.z, next_bank.z)
    wind_now = next(trace for trace in figure.frames[0].data if trace.name == "wind-Bank")
    wind_next = next(trace for trace in figure.frames[1].data if trace.name == "wind-Bank")
    assert list(wind_now.x) != list(wind_next.x)
    last_bank = next(trace for trace in figure.frames[-1].data if trace.name == "Bank")
    assert not np.allclose(first_bank.z, last_bank.z)
    assert "rolling baseline" in figure.layout.annotations[-1].text
