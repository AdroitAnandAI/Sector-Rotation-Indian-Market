"""Streamlit entry for the Financial Flight Dynamics view.

The landscape is cached for a selection. Play, the timeline, and the camera
run in the page, so they do not reload prices or recalculate the indices.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from flight_dynamics.scene_model import scene_from_prices
from flight_dynamics.scene_view import scene_html
from market_weather.weather_calculator import WeatherConfig
from rrg_calculator import RRGCalculator


def cache_token(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    config: WeatherConfig,
    benchmark_name: str,
) -> tuple:
    """Identity of the inputs. A new token rebuilds the landscape."""
    closes = tuple(
        (symbol, round(float(series.iloc[-1]), 6), int(len(series)))
        for symbol, series in sorted(prices.items())
    )
    return (
        config.timeframe,
        int(config.ema_roc_span),
        int(config.roc_shift),
        int(config.display_window),
        benchmark_name,
        round(float(benchmark.iloc[-1]), 6),
        int(len(benchmark)),
        closes,
    )


def render_flight_view(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    names: dict[str, str],
    benchmark_name: str,
    timeframe: str,
    ema_roc_span: int,
    roc_shift: int,
    chart_slot,
    tail_count: int = 8,
) -> None:
    """Draw the flight landscape for names that already have price history."""
    config = WeatherConfig.for_timeframe(
        timeframe,
        ema_roc_span=int(ema_roc_span),
        roc_shift=int(roc_shift),
    )
    calculator = RRGCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
        use_standard_jdk=False,
    )
    token = cache_token(prices, benchmark, config, benchmark_name)
    cached = st.session_state.get("flight_scene_cache")
    if cached is None or cached.get("token") != token:
        with st.spinner("Building the financial flight landscape..."):
            try:
                scene = scene_from_prices(
                    prices,
                    benchmark,
                    calculator,
                    config,
                    benchmark_name=benchmark_name,
                    names=names,
                )
            except ValueError as exc:
                chart_slot.warning(_public_error(str(exc)))
                return
        st.session_state["flight_scene_cache"] = {"token": token, "scene": scene}
    else:
        scene = cached["scene"]
    count = max(1, min(10, int(tail_count)))
    scene = dict(scene)
    scene["tail_count"] = count
    # A different placeholder for each tail length forces a new iframe.
    # Updating one iframe in place kept the previous trajectory length.
    html = scene_html(scene)
    with chart_slot.container():
        holders = [st.empty() for _ in range(10)]
        with holders[count - 1]:
            st.components.v1.html(html, height=860, scrolling=False)


def _public_error(message: str) -> str:
    if "RS-Ratio" in message or "RS-Momentum" in message or "enough completed history" in message:
        return "These names do not yet share a completed date with all three indices."
    return message
