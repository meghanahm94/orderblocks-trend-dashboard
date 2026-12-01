"""
MT5 data fetch layer for the order-blocks dashboard.

Pulls a generous, fixed count of recent closed candles (far more than the lookback
window needs) so the period-234 ZigZag has enough trailing context to compute
correctly right at the edge of the lookback window, and drops whatever bar is still
forming so every downstream calculation only ever sees closed candles.

H4 SESSION ALIGNMENT
--------------------
MT5's TIMEFRAME_H4 always aligns bars to midnight. That is correct for FX (GBPUSDp
has H1 bars for all 24 hours) but WRONG for metals: XAUUSDp has a daily maintenance
break from 00:00-01:00, so its session runs 01:00-23:00 and MT4 builds H4 bars on an
01:00 / 05:00 / 09:00 / 13:00 / 17:00 / 21:00 grid. Asking MT5 for H4 on such a symbol
yields a malformed 3-hour first bar of each day (H1 01,02,03) and shifts every other
bar an hour off the chart the user actually reads -- which changes candle direction,
C1 selection and breaker levels.

So H4 is built here by resampling H1 onto the symbol's real session-start hour,
detected from the data. For FX this reproduces MT5's own H4 bars exactly.
"""
import time
from datetime import timedelta

import MetaTrader5 as mt5
import pandas as pd

# One H1 pull per symbol serves both timeframes: H1 uses the tail, H4 is resampled from
# the whole thing. 8000 H1 bars is ~11 months -> ~2000 H4 bars, comfortably covering the
# 180-day H4 lookback plus the 234 bars of trailing context the ZigZag needs.
FETCH_BARS = 5000       # bars handed to the H1 timeframe
H1_SOURCE_BARS = 8000   # H1 history pulled per symbol
BAR_CACHE_TTL = 20      # seconds; stops one dashboard refresh refetching a symbol twice

_h1_cache = {}

# Period-234 pivots are rare (roughly one every few weeks), so a tight window can
# legitimately contain zero CONFIRMED ones. These windows decide which pivot is the
# newest candidate; an established trend is allowed to persist beyond them (flagged
# as stale) rather than evaporating -- see dashboard_state.original_trend_state.
LOOKBACK = {
    "H4": timedelta(days=180),  # ~6 months
    "H1": timedelta(days=90),   # ~3 months
}

TIMEFRAME_MAP = {
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
}

BAR_SECONDS = {
    "H1": 3600,
    "H4": 4 * 3600,
}

OHLC_AGG = {"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum"}


def ensure_connected():
    if not mt5.initialize():
        raise RuntimeError(f"MT5 initialize() failed: {mt5.last_error()}")


def get_point(symbol):
    info = mt5.symbol_info(symbol)
    if info is None:
        mt5.symbol_select(symbol, True)
        info = mt5.symbol_info(symbol)
    if info is None:
        raise RuntimeError(f"Symbol {symbol} not found: {mt5.last_error()}")
    return info.point


def _fetch_h1(symbol, count):
    ensure_connected()
    if not mt5.symbol_select(symbol, True):
        raise RuntimeError(f"symbol_select({symbol}) failed: {mt5.last_error()}")
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_H1, 0, count)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"copy_rates_from_pos({symbol}, H1) failed: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    return df.sort_values("time").reset_index(drop=True)


def _fetch_h1_cached(symbol, count=H1_SOURCE_BARS):
    now = time.time()
    ent = _h1_cache.get(symbol)
    if ent and (now - ent["at"]) < BAR_CACHE_TTL:
        return ent["df"]
    df = _fetch_h1(symbol, count)
    _h1_cache[symbol] = {"df": df, "at": now}
    return df


def session_start_hour(h1_df, sample_days=30):
    """The symbol's daily session-start hour, from the hours actually present in H1.
    0 for FX; 1 for metals with a 00:00-01:00 daily break."""
    recent = h1_df[h1_df["time"] >= h1_df["time"].iloc[-1] - timedelta(days=sample_days)]
    hours = set(recent["time"].dt.hour)
    for h in range(24):
        if h in hours:
            return h
    return 0


def _drop_forming(df, bar_seconds):
    if len(df) and df["time"].iloc[-1] + pd.Timedelta(seconds=bar_seconds) > pd.Timestamp.now():
        return df.iloc[:-1].reset_index(drop=True)
    return df


def fetch_closed_candles(symbol, tf_name):
    """
    Returns (df, lookback_start_time).
    df: closed candles only, oldest -> newest, columns time/open/high/low/close/tick_volume.
    lookback_start_time: pd.Timestamp marking where the "fixed lookback period" begins,
        for filtering which period-234 pivots count as candidates for PF1.
    """
    if tf_name == "H1":
        df = _drop_forming(_fetch_h1_cached(symbol), BAR_SECONDS["H1"])
        df = df.tail(FETCH_BARS).reset_index(drop=True)
    elif tf_name == "H4":
        h1 = _drop_forming(_fetch_h1_cached(symbol), BAR_SECONDS["H1"])
        start_hour = session_start_hour(h1)
        origin = pd.Timestamp("2020-01-01") + pd.Timedelta(hours=start_hour)
        df = (h1.set_index("time")
                .resample("4h", origin=origin)
                .agg(OHLC_AGG)
                .dropna()
                .reset_index())
        df = _drop_forming(df, BAR_SECONDS["H4"])
    else:
        raise ValueError(f"unsupported timeframe {tf_name}")

    if df.empty:
        raise RuntimeError(f"no closed candles for {symbol} {tf_name}")

    lookback_start = df["time"].iloc[-1] - LOOKBACK[tf_name]
    return df, lookback_start
