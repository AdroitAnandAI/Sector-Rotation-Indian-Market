"""Shared history for the sector rotation landscape.

Performance Index and Velocity Index come only from ``IndexCalculator``.
Acceleration is the one-bar change in the Velocity Index. This module does not
recalculate those two indices.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from index_calculator import IndexCalculator


@dataclass(frozen=True)
class HistoryConfig:
    """Windows for one timeframe. The index spans come from the app."""

    timeframe: str = "weekly"
    ema_roc_span: int = 14
    roc_shift: int = 10
    excess_window: int = 4
    display_window: int = 26
    gap_limit_days: int = 12

    @staticmethod
    def for_timeframe(
        timeframe: str,
        ema_roc_span: int = 14,
        roc_shift: int | None = None,
        **overrides,
    ) -> "HistoryConfig":
        tf = (timeframe or "weekly").strip().lower()
        presets = {
            "daily": dict(roc_shift=20, excess_window=20, display_window=40, gap_limit_days=5),
            "weekly": dict(roc_shift=10, excess_window=4, display_window=26, gap_limit_days=12),
            "monthly": dict(roc_shift=3, excess_window=3, display_window=12, gap_limit_days=40),
        }
        if tf not in presets:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        base = presets[tf]
        if roc_shift is not None:
            base["roc_shift"] = int(roc_shift)
        base.update(overrides)
        return HistoryConfig(timeframe=tf, ema_roc_span=int(ema_roc_span), **base)

    @property
    def min_bars(self) -> int:
        return int(self.ema_roc_span) + int(self.roc_shift) + int(self.excess_window) + 5


@dataclass
class SectorRecord:
    symbol: str
    name: str
    frame: pd.DataFrame


@dataclass
class SectorBook:
    config: HistoryConfig
    benchmark_name: str
    sectors: dict[str, SectorRecord]
    dates: pd.DatetimeIndex


def _naive_index(series: pd.Series) -> pd.Series:
    """Calendar dates in Asia/Kolkata, last value kept for a duplicate date. No fill."""
    out = pd.to_numeric(series, errors="coerce")
    idx = pd.to_datetime(series.index)
    tz = getattr(idx, "tz", None)
    if tz is not None:
        idx = idx.tz_convert("Asia/Kolkata").tz_localize(None)
    out = pd.Series(out.to_numpy(), index=pd.DatetimeIndex(idx).normalize())
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


def drop_incomplete_period(series: pd.Series, timeframe: str, as_of: pd.Timestamp) -> pd.Series:
    """Drop a trailing bar whose week, month, or session is still open at ``as_of``."""
    if series is None or len(series) == 0:
        return series
    as_of = pd.Timestamp(as_of)
    if as_of.tzinfo is not None:
        as_of = as_of.tz_convert("Asia/Kolkata").tz_localize(None)
    last = pd.Timestamp(series.index[-1])
    tf = timeframe.lower()
    if tf == "weekly":
        week_end = last.normalize() + pd.Timedelta(days=(4 - last.weekday()) % 7)
        if as_of < week_end + pd.Timedelta(hours=16):
            return series.iloc[:-1]
    elif tf == "monthly":
        month_end = last.normalize() + pd.offsets.MonthEnd(0)
        if as_of.normalize() < month_end:
            return series.iloc[:-1]
    elif tf == "daily":
        if last.normalize() == as_of.normalize() and as_of.hour < 16:
            return series.iloc[:-1]
    return series


def excess_return(
    sector: pd.Series,
    benchmark: pd.Series,
    window: int,
    gap_limit_days: int,
) -> pd.Series:
    """Sector price return minus benchmark price return over ``window`` bars.

    A step that skips more calendar time than ``window * gap_limit_days`` is
    left missing, so a hole is not treated as a real holding-period return.
    """
    window = int(window)
    sector_ret = sector / sector.shift(window) - 1.0
    bench_ret = benchmark / benchmark.shift(window) - 1.0
    excess = sector_ret - bench_ret
    span_days = pd.Series(np.nan, index=sector.index, dtype=float)
    idx = sector.index
    for i in range(window, len(idx)):
        span_days.iloc[i] = (idx[i] - idx[i - window]).days
    max_span = float(gap_limit_days) * float(window)
    return excess.where(span_days <= max_span)


def bar_change(series: pd.Series, gap_limit_days: int) -> pd.Series:
    """Change from the previous bar. A calendar gap stays missing."""
    delta_days = pd.Series(series.index, index=series.index).diff().dt.days
    consecutive = delta_days.notna() & (delta_days > 0) & (delta_days <= gap_limit_days)
    return series.diff().where(consecutive)


def acceleration_change(velocity: pd.Series, gap_limit_days: int) -> pd.Series:
    """One-bar change in the Velocity Index. A calendar gap stays missing."""
    return bar_change(velocity, gap_limit_days)


def build_universe(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    calculator: IndexCalculator,
    config: HistoryConfig,
    benchmark_name: str = "NIFTY",
    names: dict[str, str] | None = None,
    as_of: pd.Timestamp | None = None,
) -> SectorBook:
    """Align closes, run the existing index calculator, and keep one shared window."""
    if calculator.ema_roc_span != config.ema_roc_span or calculator.roc_shift != config.roc_shift:
        raise ValueError("Calculator spans must match the history window so the view uses the app parameters")
    if as_of is None:
        as_of = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)

    names = names or {}
    bench = drop_incomplete_period(_naive_index(benchmark), config.timeframe, as_of)
    sectors: dict[str, SectorRecord] = {}
    for symbol, close in prices.items():
        sector = drop_incomplete_period(_naive_index(close), config.timeframe, as_of)
        joined = pd.concat(
            [sector.rename("sector"), bench.rename("benchmark")],
            axis=1,
            join="inner",
        ).dropna()
        if len(joined) < config.min_bars:
            continue
        performance = calculator.performance_index(joined["sector"], joined["benchmark"])
        velocity = calculator.velocity_index(performance)
        excess = excess_return(joined["sector"], joined["benchmark"], config.excess_window, config.gap_limit_days)
        frame = pd.DataFrame(
            {
                "close": joined["sector"],
                "benchmark_close": joined["benchmark"],
                "price_ratio": joined["sector"] / joined["benchmark"],
                "excess_return": excess,
                "performance_index": performance,
                "velocity_index": velocity,
                "acceleration_change": acceleration_change(velocity, config.gap_limit_days),
                "performance_change": bar_change(performance, config.gap_limit_days),
            },
            index=joined.index,
        )
        sectors[symbol] = SectorRecord(symbol=symbol, name=names.get(symbol, symbol), frame=frame)

    if not sectors:
        raise ValueError("No name has enough completed history for the landscape")

    valid = []
    for history in sectors.values():
        ok = history.frame[["excess_return", "performance_index", "velocity_index"]].dropna().index
        valid.append(pd.DatetimeIndex(ok))
    common = valid[0]
    for index in valid[1:]:
        common = common.intersection(index)
    common = pd.DatetimeIndex(sorted(common))
    if common.empty:
        raise ValueError("These names do not yet share a completed date with all three indices.")
    if len(common) > config.display_window:
        common = common[-int(config.display_window) :]

    ordered = {sym: sectors[sym] for sym in sorted(sectors)}
    return SectorBook(
        config=config,
        benchmark_name=benchmark_name,
        sectors=ordered,
        dates=pd.DatetimeIndex(common),
    )
