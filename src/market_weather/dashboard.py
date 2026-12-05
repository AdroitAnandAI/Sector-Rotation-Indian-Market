"""Streamlit panel for the Market Weather landscape.

The chart is built once per data token and kept in session state. Playback runs
inside the figure, so moving the date slider does not reload prices or
recalculate Enhanced RS-Ratio and RS-Momentum.
"""

from __future__ import annotations

from typing import Iterable

import pandas as pd
import streamlit as st

from market_weather.rotation_detector import notes_for_date
from market_weather.weather_calculator import WeatherConfig, WeatherUniverse, build_universe
from market_weather.weather_visualizer import build_history_figure
from rrg_calculator import RRGCalculator


_STATES = (
    "Emerging Strength",
    "Established Strength",
    "Losing Momentum",
    "Deteriorating Strength",
    "Recovering",
    "Neutral/Transitioning",
)


def cache_token(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    config: WeatherConfig,
    benchmark_name: str,
) -> tuple:
    """Identity of the inputs. A new token means the figure should be rebuilt."""
    parts: list = [
        config.timeframe,
        int(config.ema_roc_span),
        int(config.roc_shift),
        int(config.display_window),
        int(config.excess_window),
        benchmark_name,
        str(pd.Timestamp(benchmark.index[-1]).date()) if len(benchmark) else "",
        round(float(benchmark.iloc[-1]), 4) if len(benchmark) else None,
    ]
    for symbol in sorted(prices):
        series = prices[symbol]
        parts.append(symbol)
        parts.append(int(len(series)))
        parts.append(round(float(series.iloc[-1]), 4) if len(series) else None)
    return tuple(parts)


def sector_brief(universe: WeatherUniverse, symbol: str) -> dict | None:
    """Latest completed readings for one island, plus the paths drawn as sparklines."""
    history = universe.sectors.get(symbol)
    if history is None or len(universe.dates) == 0:
        return None
    when = universe.dates[-1]
    if when not in history.frame.index:
        return None
    row = history.frame.loc[when]
    note = next((item for item in notes_for_date(universe, when) if item.symbol == symbol), None)
    window = history.frame.reindex(universe.dates)
    return {
        "symbol": symbol,
        "name": history.name,
        "date": pd.Timestamp(when),
        "rank": row["rank"],
        "excess_return": float(row["excess_return"]),
        "relative_price": float(row["relative_price"]),
        "rs_ratio": float(row["rs_ratio"]),
        "rs_momentum": float(row["rs_momentum"]),
        "rs_acceleration": float(row["rs_acceleration"]) if pd.notna(row["rs_acceleration"]) else None,
        "rank_change": None if pd.isna(row["rank_change"]) else float(row["rank_change"]),
        "persistence": None if pd.isna(row["persistence"]) else int(row["persistence"]),
        "state": note.state if note else "Neutral/Transitioning",
        "narrative": note.narrative if note else "",
        "rs_ratio_path": window["rs_ratio"].dropna(),
        "rs_momentum_path": window["rs_momentum"].dropna(),
        "excess_path": window["excess_return"].dropna(),
    }


def rotation_groups(universe: WeatherUniverse) -> dict[str, list[str]]:
    """Latest-date groups for the summary panel."""
    when = universe.dates[-1]
    grouped = {state: [] for state in _STATES}
    for note in notes_for_date(universe, when):
        grouped.setdefault(note.state, []).append(note.name)
    moves = []
    for history in universe.sectors.values():
        if when not in history.frame.index:
            continue
        change = history.frame.at[when, "rank_change"]
        if pd.notna(change) and float(change) != 0.0:
            moves.append((history.name, float(change)))
    improved = [name for name, change in sorted(moves, key=lambda item: -item[1]) if change > 0][:4]
    declined = [name for name, change in sorted(moves, key=lambda item: item[1]) if change < 0][:4]
    grouped["Biggest rank improvements"] = improved
    grouped["Biggest rank declines"] = declined
    return grouped


def render_weather_view(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    names: dict[str, str],
    benchmark_name: str,
    timeframe: str,
    ema_roc_span: int,
    roc_shift: int,
    chart_slot,
) -> None:
    """Draw the landscape and the reading panels. Prices are not fetched here."""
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
    cached = st.session_state.get("weather_cache")
    if cached is None or cached.get("token") != token:
        with st.spinner("Building the market weather landscape..."):
            universe = build_universe(
                prices,
                benchmark,
                calculator,
                config,
                benchmark_name=benchmark_name,
                names=names,
            )
            figure = build_history_figure(universe, substeps=3)
        st.session_state["weather_cache"] = {"token": token, "universe": universe, "figure": figure}
    else:
        universe = cached["universe"]
        figure = cached["figure"]

    when = pd.Timestamp(universe.dates[-1])
    with chart_slot.container():
        st.markdown("### Market Weather System")
        st.caption(
            "Sector strength · relative momentum · rotation intelligence · "
            f"{benchmark_name} · {config.timeframe} · {when.strftime('%d %b %Y')} · "
            f"{len(universe.sectors)} sectors · {config.excess_window}-bar excess return"
        )
        event = st.plotly_chart(
            figure,
            key="market_weather_chart",
            height=740,
            theme=None,
            on_select="rerun",
            selection_mode="points",
            config={"displayModeBar": False},
        )
    _apply_chart_click(event, list(universe.sectors))
    _render_sector_panel(universe, benchmark_name)
    _render_rotation_panel(universe)


def _apply_chart_click(event, symbols: Iterable[str]) -> None:
    allowed = list(symbols)
    if not allowed:
        return
    points = []
    if event is not None:
        selection = event.selection if hasattr(event, "selection") else event.get("selection", {})
        points = list(selection.get("points") or []) if selection is not None else []
    clicked = None
    for point in points:
        custom = point.get("customdata") if isinstance(point, dict) else None
        if isinstance(custom, str) and custom:
            clicked = custom
            break
        if custom is not None:
            try:
                values = list(custom)
            except TypeError:
                values = []
            if values:
                clicked = values[0]
                break
    signature = clicked or ""
    if clicked in allowed and signature != st.session_state.get("weather_click_sig"):
        st.session_state["weather_click_sig"] = signature
        st.session_state["weather_sector"] = clicked
    if st.session_state.get("weather_sector") not in allowed:
        st.session_state["weather_sector"] = allowed[0]


def _render_sector_panel(universe: WeatherUniverse, benchmark_name: str) -> None:
    labels = {symbol: history.name for symbol, history in universe.sectors.items()}
    symbol = st.selectbox(
        "Sector",
        options=list(labels),
        format_func=lambda item: labels[item],
        key="weather_sector",
    )
    brief = sector_brief(universe, symbol)
    if brief is None:
        st.info("That sector has no completed reading on the latest date.")
        return
    st.markdown(f"**{brief['name']}** · {brief['state']}")
    st.write(brief["narrative"])
    rank = "n/a" if pd.isna(brief["rank"]) else str(int(brief["rank"]))
    rank_change = "n/a" if brief["rank_change"] is None else f"{brief['rank_change']:+.0f}"
    accel = "n/a" if brief["rs_acceleration"] is None else f"{brief['rs_acceleration']:+.2f}"
    persistence = "n/a" if brief["persistence"] is None else str(brief["persistence"])
    left, right = st.columns(2)
    left.metric("Excess return vs benchmark", f"{brief['excess_return'] * 100:+.2f}%")
    right.metric("RS-Ratio rank", rank, delta=None if rank_change == "n/a" else f"{rank_change} places")
    c1, c2, c3 = st.columns(3)
    c1.metric("Relative price", f"{brief['relative_price']:.4f}")
    c2.metric("RS-Ratio", f"{brief['rs_ratio']:.2f}")
    c3.metric("RS-Momentum", f"{brief['rs_momentum']:.2f}")
    st.caption(
        f"RS acceleration {accel}. Momentum persistence {persistence} bars. "
        f"Excess return is the price return minus {benchmark_name} over "
        f"{universe.config.excess_window} completed bars. "
        "RS-Ratio 100 is a rolling baseline, not a percent return. "
        "RS-Momentum 100 means that baseline is unchanged, not a price return."
    )
    s1, s2, s3 = st.columns(3)
    s1.caption("RS-Ratio")
    s1.line_chart(brief["rs_ratio_path"], height=140)
    s2.caption("RS-Momentum")
    s2.line_chart(brief["rs_momentum_path"], height=140)
    s3.caption("Excess return")
    s3.line_chart(brief["excess_path"], height=140)


def _render_rotation_panel(universe: WeatherUniverse) -> None:
    groups = rotation_groups(universe)
    st.markdown("**Rotation intelligence**")
    show = [
        "Emerging Strength",
        "Established Strength",
        "Losing Momentum",
        "Deteriorating Strength",
        "Biggest rank improvements",
        "Biggest rank declines",
    ]
    columns = st.columns(3)
    for index, title in enumerate(show):
        names = groups.get(title) or []
        columns[index % 3].markdown(f"**{title}**")
        columns[index % 3].write(", ".join(names) if names else "—")
