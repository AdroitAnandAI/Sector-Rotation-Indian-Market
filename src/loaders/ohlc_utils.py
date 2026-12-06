"""
Resample daily OHLC into the candles the landscape expects.

AngelOneLoader applies this inline. Kite Connect only returns daily bars, so
KiteLoader uses the same rules here: week ending Friday, drop a week that ends
more than two days after the last trading day, month-end bars, then keep the
last ``period`` rows.
"""
from __future__ import annotations

import logging
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


def resample_ohlc(
    df: pd.DataFrame,
    tf: str,
    period: int,
    symbol: str,
) -> Optional[pd.DataFrame]:
    """Return daily, weekly, or monthly OHLC limited to ``period`` rows."""
    if df is None or len(df) == 0:
        logger.warning(f"No data to resample for {symbol} ({tf})")
        return None

    if tf == "weekly":
        today = pd.Timestamp.now().normalize()
        last_trading_day_in_data = df.index[-1]
        if isinstance(last_trading_day_in_data, pd.Timestamp):
            last_trading_day_normalized = last_trading_day_in_data.normalize()
        else:
            last_trading_day_normalized = pd.Timestamp(last_trading_day_in_data).normalize()

        if last_trading_day_normalized.date() == today.date() and len(df) > 1:
            df_index_normalized = pd.to_datetime(df.index).normalize()
            if df_index_normalized.tz is not None:
                today_tz = (
                    today.tz_localize(df_index_normalized.tz)
                    if today.tz is None
                    else today.tz_convert(df_index_normalized.tz)
                )
            else:
                today_tz = today.tz_localize(None) if today.tz is not None else today
            df_filtered = df[df_index_normalized < today_tz]
            if len(df_filtered) < 10:
                df_filtered = df
        else:
            df_filtered = df

        df_weekly = df_filtered.resample("W-FRI").agg(
            {
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum",
            }
        ).dropna()

        if len(df_filtered) > 0 and len(df_weekly) > 0:
            last_trading_day = df_filtered.index[-1]
            last_trading_day_normalized = pd.Timestamp(last_trading_day).normalize()
            last_weekly_date = df_weekly.index[-1]
            last_weekly_date_normalized = pd.Timestamp(last_weekly_date).normalize()
            days_diff = (last_weekly_date_normalized - last_trading_day_normalized).days
            if days_diff > 2:
                df_weekly = df_weekly.iloc[:-1]

        df = df_weekly
        if len(df) == 0:
            logger.warning(f"No complete weekly data after filtering for {symbol}")
            return None
    elif tf == "monthly":
        # 'ME' is month-end. Pandas removed the old 'M' alias.
        df = df.resample("ME").agg(
            {
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum",
            }
        ).dropna()
        if len(df) == 0:
            logger.warning(f"No data to resample for {symbol} (monthly)")
            return None

    if len(df) > period:
        df = df.iloc[-period:]

    if len(df) == 0:
        logger.warning(f"No data after processing for {symbol}")
        return None
    return df
