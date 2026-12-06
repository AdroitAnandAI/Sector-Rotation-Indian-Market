"""Performance Index and Velocity Index.

The arithmetic below is the existing Enhanced calculation. Only the names changed.
"""

from __future__ import annotations

import pandas as pd
import numpy as np


class IndexCalculator:
    """EMA span ``m`` and shift ``k`` for the Performance and Velocity indices."""

    def __init__(self, ema_roc_span: int = 14, roc_shift: int = 10):
        self.ema_roc_span = int(ema_roc_span)
        self.roc_shift = int(roc_shift)

    def performance_index(self, sector: pd.Series, benchmark: pd.Series) -> pd.Series:
        """100 times the smoothed price ratio divided by its own rolling mean.

        100 means the smoothed ratio is at its own recent baseline.
        """
        ratio = sector / benchmark
        smoothed = ratio.ewm(span=self.ema_roc_span, adjust=False).mean()
        baseline = smoothed.rolling(window=self.ema_roc_span).mean()
        return 100 * smoothed / baseline.replace(0, np.nan)

    def velocity_index(self, performance: pd.Series) -> pd.Series:
        """100 plus 100 times the smoothed bar-to-bar change in the Performance Index.

        100 means that smoothed change was zero.
        """
        shifted = performance.shift(self.roc_shift)
        change = (performance - shifted) / shifted.replace(0, np.nan)
        smoothed = change.ewm(span=self.ema_roc_span, adjust=False).mean()
        return 100 + 100 * smoothed

    def process_series(self, series: pd.Series) -> pd.Series:
        """Drop duplicate dates and keep the series in calendar order."""
        if series.index.has_duplicates:
            series = series.loc[~series.index.duplicated()]
        if not series.index.is_monotonic_increasing:
            series = series.sort_index(ascending=True)
        return series
