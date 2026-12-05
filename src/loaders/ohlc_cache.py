"""Process-wide cache of RRG candles that were fetched successfully.

Index, Stock, and ETF share one benchmark and often repeat a symbol. A later
chart build on the same day reuses the frame instead of calling the broker
again. A failed fetch is not stored, so the next build can retry that symbol.
The calendar day is part of the key, so the next day fetches again.
"""
from __future__ import annotations

import hashlib
import pickle
import threading
from datetime import date, datetime
from pathlib import Path

import pandas as pd

_lock = threading.Lock()
_frames: dict = {}
_CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "rrg_ohlc"


def cache_day(end) -> date:
    if isinstance(end, datetime):
        return end.date()
    return date.today()


def _disk_path(key) -> Path:
    digest = hashlib.sha256(repr(key).encode("utf-8")).hexdigest()
    return _CACHE_DIR / digest[:2] / f"{digest}.pkl"


def get_frame(key):
    """Return a copy of a cached frame, or None."""
    with _lock:
        cached = _frames.get(key)
    if cached is None:
        path = _disk_path(key)
        try:
            if path.is_file():
                cached = pickle.loads(path.read_bytes())
        except Exception:
            cached = None
        if isinstance(cached, pd.DataFrame) and not cached.empty:
            with _lock:
                _frames[key] = cached
        else:
            cached = None
    if cached is None or getattr(cached, "empty", True):
        return None
    return cached.copy()


def put_frame(key, df) -> None:
    """Remember a non-empty frame. Empty and failed results are ignored."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        return
    stored = df.copy()
    with _lock:
        _frames[key] = stored
        if len(_frames) > 400:
            for old in list(_frames)[:100]:
                _frames.pop(old, None)
    try:
        path = _disk_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(stored, protocol=4))
    except Exception:
        return
