"""Streamlit entry for the Sector Rotation Dynamics view.

The landscape is cached for a selection. Play, the timeline, and the camera
run in the page, so they do not reload prices or recalculate the indices.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from sector_rotation_dynamics.scene_model import scene_from_prices
from sector_rotation_dynamics.scene_view import scene_html
from index_calculator import IndexCalculator
from sector_history import HistoryConfig


def cache_token(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    config: HistoryConfig,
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


def render_sector_rotation_view(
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
    """Draw the sector rotation landscape for names that already have price history."""
    config = HistoryConfig.for_timeframe(
        timeframe,
        ema_roc_span=int(ema_roc_span),
        roc_shift=int(roc_shift),
    )
    calculator = IndexCalculator(
        ema_roc_span=config.ema_roc_span,
        roc_shift=config.roc_shift,
    )
    token = cache_token(prices, benchmark, config, benchmark_name)
    cached = st.session_state.get("sector_rotation_scene_cache")
    if cached is None or cached.get("token") != token:
        with st.spinner("Building the sector rotation landscape..."):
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
                st.session_state["latest_readings"] = []
                chart_slot.warning(_public_error(str(exc)))
                return
        st.session_state["sector_rotation_scene_cache"] = {"token": token, "scene": scene}
        st.session_state["latest_readings"] = _readings(scene)
    else:
        scene = cached["scene"]
        st.session_state["latest_readings"] = _readings(scene)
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


def _readings(scene: dict) -> list[dict]:
    """Latest completed date, in the same units the landscape draws."""
    if not scene.get("frames"):
        return []
    rows = []
    for sector in scene["frames"][-1]["sectors"]:
        rows.append(
            {
                "Name": sector["name"],
                "Performance Index": round(float(sector["x"]), 2),
                "Velocity Index": round(float(sector["y"]), 2),
                "Acceleration Index": round(float(sector["z"]), 2),
                "Region": sector["region_name"] or "On a benchmark plane",
            }
        )
    rows.sort(key=lambda row: row["Name"])
    return rows


def _public_error(message: str) -> str:
    if "enough completed history" in message or "do not yet share" in message:
        return "These names do not yet share a completed date with all three indices."
    return message
