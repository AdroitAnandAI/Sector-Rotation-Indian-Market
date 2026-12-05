"""Financial inputs for the Market Weather landscape.

Enhanced RS-Ratio and RS-Momentum come only from ``RRGCalculator``. This module
does not reimplement those formulas.

Separate measurements, which the chart must not treat as interchangeable:

* Excess return is the sector's price return minus the benchmark's price return
  over the same completed bars. It decides mountain versus reverse mountain.
* RS-Momentum's distance from 100 is amplitude. 100 means the smoothed RS-Ratio
  is unchanged. It is not a percent price return.
* RS-Ratio is the normalised relative-price series. 100 is that series' own
  rolling baseline, not outperformance versus the benchmark. Terrain width uses
  it because raw close/benchmark levels are not comparable across sectors.
* RS acceleration is the change in RS-Momentum from the previous completed bar.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from rrg_calculator import RRGCalculator


@dataclass(frozen=True)
class WeatherConfig:
    """Windows and tolerances for one timeframe. Indicator spans come from the app."""

    timeframe: str = "weekly"
    ema_roc_span: int = 14
    roc_shift: int = 10
    excess_window: int = 4
    display_window: int = 26
    gap_limit_days: int = 12
    excess_neutral: float = 0.005
    momentum_neutral: float = 0.15
    rank_lookback: int = 3

    @staticmethod
    def for_timeframe(timeframe: str, ema_roc_span: int = 14, roc_shift: int | None = None, **overrides) -> "WeatherConfig":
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
        return WeatherConfig(timeframe=tf, ema_roc_span=int(ema_roc_span), **base)

    @property
    def min_bars(self) -> int:
        return int(self.ema_roc_span) + int(self.roc_shift) + int(self.excess_window) + 5


@dataclass(frozen=True)
class ScaleBook:
    """Shared clips for one historical window. Every frame uses the same book."""

    momentum_limit: float
    rs_low: float
    rs_high: float
    accel_limit: float


@dataclass
class SectorHistory:
    symbol: str
    name: str
    frame: pd.DataFrame


@dataclass
class WeatherUniverse:
    config: WeatherConfig
    benchmark_name: str
    sectors: dict[str, SectorHistory]
    dates: pd.DatetimeIndex
    scales: ScaleBook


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


def rs_acceleration(momentum: pd.Series, gap_limit_days: int) -> pd.Series:
    """Change in RS-Momentum from the previous bar. A calendar gap stays missing."""
    return bar_change(momentum, gap_limit_days)


def orientation_from_excess(excess: float, neutral: float) -> int:
    """1 mountain, -1 reverse mountain, 0 flat. Uses excess return only."""
    if excess is None or not np.isfinite(excess):
        return 0
    if excess > neutral:
        return 1
    if excess < -neutral:
        return -1
    return 0


def _robust_limit(values: np.ndarray, floor: float, cap: float, quantile: float = 0.9) -> float:
    clean = values[np.isfinite(values)]
    if clean.size == 0:
        return floor
    limit = float(np.quantile(np.abs(clean), quantile))
    return float(min(cap, max(floor, limit)))


def compute_scales(frames: list[pd.DataFrame], dates: pd.DatetimeIndex) -> ScaleBook:
    """One clip range for momentum, RS-Ratio width, and acceleration."""
    momentum = []
    rs = []
    accel = []
    for frame in frames:
        part = frame.reindex(dates)
        momentum.append(part["rs_momentum"].to_numpy(dtype=float) - 100.0)
        rs.append(part["rs_ratio"].to_numpy(dtype=float))
        accel.append(part["rs_acceleration"].to_numpy(dtype=float))
    mom = np.concatenate(momentum) if momentum else np.array([])
    rs_all = np.concatenate(rs) if rs else np.array([])
    acc = np.concatenate(accel) if accel else np.array([])
    rs_clean = rs_all[np.isfinite(rs_all)]
    if rs_clean.size == 0:
        rs_low, rs_high = 99.0, 101.0
    else:
        rs_low = float(np.quantile(rs_clean, 0.08))
        rs_high = float(np.quantile(rs_clean, 0.92))
        if rs_high - rs_low < 1.0:
            mid = 0.5 * (rs_low + rs_high)
            rs_low, rs_high = mid - 0.5, mid + 0.5
    return ScaleBook(
        momentum_limit=_robust_limit(mom, floor=0.45, cap=6.0),
        rs_low=rs_low,
        rs_high=rs_high,
        accel_limit=_robust_limit(acc, floor=0.08, cap=2.0),
    )


def _assign_cross_section(universe_frames: dict[str, pd.DataFrame], dates: pd.DatetimeIndex, lookback: int) -> None:
    """Rank by RS-Ratio (1 = highest) and momentum persistence. In place."""
    lookback = max(1, int(lookback))
    ranks: dict[str, list[float]] = {sym: [] for sym in universe_frames}
    for date in dates:
        scores = []
        for sym, frame in universe_frames.items():
            if date not in frame.index:
                scores.append((sym, np.nan))
                continue
            scores.append((sym, float(frame.at[date, "rs_ratio"])))
        finite = [(sym, value) for sym, value in scores if np.isfinite(value)]
        finite.sort(key=lambda item: (-item[1], item[0]))
        placed = {sym: rank for rank, (sym, _) in enumerate(finite, start=1)}
        for sym in universe_frames:
            ranks[sym].append(float(placed[sym]) if sym in placed else np.nan)

    for sym, frame in universe_frames.items():
        rank = pd.Series(ranks[sym], index=dates, dtype=float)
        frame["rank"] = rank.reindex(frame.index)
        previous = rank.shift(1)
        frame["rank_change"] = (previous - rank).reindex(frame.index)
        frame["rank_change_lookback"] = (rank.shift(lookback) - rank).reindex(frame.index)
        momentum = frame["rs_momentum"]
        side = np.sign(momentum - 100.0).replace(0.0, np.nan)
        persistence = []
        run = 0
        last_side = 0.0
        for date in frame.index:
            if date not in dates:
                persistence.append(np.nan)
                continue
            current = side.get(date, np.nan)
            if not np.isfinite(current) or current == 0:
                run = 0
                last_side = 0.0
            elif current == last_side:
                run += 1
            else:
                run = 1
                last_side = current
            persistence.append(run)
        frame["persistence"] = pd.Series(persistence, index=frame.index, dtype=float)


def build_universe(
    prices: dict[str, pd.Series],
    benchmark: pd.Series,
    calculator: RRGCalculator,
    config: WeatherConfig,
    benchmark_name: str = "NIFTY",
    names: dict[str, str] | None = None,
    as_of: pd.Timestamp | None = None,
) -> WeatherUniverse:
    """Align closes, run the existing Enhanced calculator, and clip one window.

    ``prices`` maps a stable symbol to a close series. ``names`` supplies the
    label drawn above each island. Standard JDK is refused so this view cannot
    silently switch formulas.
    """
    if getattr(calculator, "use_standard_jdk", False):
        raise ValueError("Market Weather uses the Enhanced calculation only")
    if calculator.ema_roc_span != config.ema_roc_span or calculator.roc_shift != config.roc_shift:
        raise ValueError("Calculator spans must match WeatherConfig so the chart uses the app parameters")
    if as_of is None:
        as_of = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)

    names = names or {}
    bench = drop_incomplete_period(_naive_index(benchmark), config.timeframe, as_of)
    sectors: dict[str, SectorHistory] = {}
    for symbol, close in prices.items():
        sector = drop_incomplete_period(_naive_index(close), config.timeframe, as_of)
        joined = pd.concat(
            [sector.rename("sector"), bench.rename("benchmark")],
            axis=1,
            join="inner",
        ).dropna()
        if len(joined) < config.min_bars:
            continue
        rs_ratio = calculator.calculate_rs(joined["sector"], joined["benchmark"])
        rs_momentum = calculator.calculate_momentum(rs_ratio)
        frame = pd.DataFrame(
            {
                "close": joined["sector"],
                "benchmark_close": joined["benchmark"],
                "relative_price": joined["sector"] / joined["benchmark"],
                "excess_return": excess_return(
                    joined["sector"], joined["benchmark"], config.excess_window, config.gap_limit_days
                ),
                "rs_ratio": rs_ratio,
                "rs_momentum": rs_momentum,
                "rs_acceleration": rs_acceleration(rs_momentum, config.gap_limit_days),
                "rs_change": bar_change(rs_ratio, config.gap_limit_days),
            },
            index=joined.index,
        )
        sectors[symbol] = SectorHistory(symbol=symbol, name=names.get(symbol, symbol), frame=frame)

    if not sectors:
        raise ValueError("No sector has enough completed history for the weather landscape")

    valid = []
    for history in sectors.values():
        ok = history.frame[["excess_return", "rs_ratio", "rs_momentum"]].dropna().index
        valid.append(pd.DatetimeIndex(ok))
    common = valid[0]
    for index in valid[1:]:
        common = common.intersection(index)
    common = pd.DatetimeIndex(sorted(common))
    if common.empty:
        raise ValueError("Sectors do not share a date with excess return, RS-Ratio, and RS-Momentum")
    if len(common) > config.display_window:
        common = common[-int(config.display_window) :]

    frames = {sym: history.frame for sym, history in sectors.items()}
    _assign_cross_section(frames, common, config.rank_lookback)
    scales = compute_scales(list(frames.values()), common)
    ordered = {sym: sectors[sym] for sym in sorted(sectors)}
    return WeatherUniverse(
        config=config,
        benchmark_name=benchmark_name,
        sectors=ordered,
        dates=pd.DatetimeIndex(common),
        scales=scales,
    )
