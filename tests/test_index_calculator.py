"""The renamed calculator must match the Enhanced readings captured before the rename."""

from __future__ import annotations

import numpy as np
import pandas as pd

from index_calculator import IndexCalculator


def test_performance_and_velocity_match_the_captured_enhanced_readings():
    index = pd.bdate_range("2023-01-02", periods=80)
    sector = pd.Series(100 * np.cumprod(np.repeat(1.0012, 80)), index=index)
    sector.iloc[0] = 100
    benchmark = pd.Series(1000 * np.cumprod(np.repeat(1.0004, 80)), index=index)
    benchmark.iloc[0] = 1000
    calculator = IndexCalculator(ema_roc_span=14, roc_shift=10)
    performance = calculator.performance_index(sector, benchmark)
    velocity = calculator.velocity_index(performance)
    assert float(performance.iloc[-1]) == 100.52040449949338
    assert float(velocity.iloc[-1]) == 100.00028234751872
    assert float(performance.iloc[40]) == 100.51763119764868
    assert float(velocity.iloc[40]) == 100.02932918624883
    assert int(performance.notna().sum()) == 67
    assert int(velocity.notna().sum()) == 57
