"""
Average Daily Range, and pip conversion for display.

ADR = mean of (daily high - daily low) over the last N completed D1 bars. 10 weekday
bars and a 14-calendar-day window give the same set in practice, since D1 bars only
exist on trading days.
"""
import MetaTrader5 as mt5
import pandas as pd

ADR_DAYS = 10

# Pip size per instrument, in price units. FX is derived from digits; commodities follow
# no universal convention, so they are declared explicitly. All of these work out to
# 10 x point, matching the FX convention (gold 0.01 -> 0.1, i.e. ADR ~980 pips).
PIP_OVERRIDES = {
    "XAUUSD": 0.1,
    "XAGUSD": 0.01,
    "WTI": 0.01,
    "USOIL": 0.01,
    "BRENT": 0.01,
    "UKBRENT": 0.01,
}


def pip_size(symbol):
    info = mt5.symbol_info(symbol)
    if info is None:
        raise RuntimeError(f"symbol_info({symbol}) failed")
    base = symbol.upper()
    if base.endswith("P") and len(base) > 6:
        base = base[:-1]
    base = base.split(".")[0]
    if base in PIP_OVERRIDES:
        return PIP_OVERRIDES[base]
    # FX: a pip is the 4th decimal (2nd for JPY crosses), i.e. 10 points on a 5/3-digit feed.
    return info.point * 10 if info.digits in (3, 5) else info.point


def compute_adr(symbol, as_of=None, days=ADR_DAYS):
    """Mean daily range over the `days` completed D1 bars strictly before `as_of`
    (default: now). Returned in price units."""
    if not mt5.symbol_select(symbol, True):
        raise RuntimeError(f"symbol_select({symbol}) failed: {mt5.last_error()}")
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, days * 4 + 20)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"D1 fetch failed for {symbol}: {mt5.last_error()}")
    d = pd.DataFrame(rates)
    d["time"] = pd.to_datetime(d["time"], unit="s")
    if as_of is not None:
        d = d[d["time"] < pd.Timestamp(as_of)]
    d = d.tail(days)
    if d.empty:
        raise RuntimeError(f"no D1 bars for {symbol} before {as_of}")
    return float((d["high"] - d["low"]).mean())


def adr_in_pips(symbol, as_of=None, days=ADR_DAYS):
    return compute_adr(symbol, as_of, days) / pip_size(symbol)


def adr_lookup(symbol, days=ADR_DAYS):
    """Point-in-time ADR series, so historical pivots are judged against the ADR that
    was actually in force at the time rather than today's. Returns a DataFrame of
    time/open/adr; pair with adr_at() and today_open()."""
    if not mt5.symbol_select(symbol, True):
        raise RuntimeError(f"symbol_select({symbol}) failed: {mt5.last_error()}")
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, 400)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"D1 fetch failed for {symbol}: {mt5.last_error()}")
    d = pd.DataFrame(rates)
    d["time"] = pd.to_datetime(d["time"], unit="s")
    # shift(1) so each row's ADR covers the `days` COMPLETED bars before it. Without the
    # shift, today's row would average in today's own still-forming range, making ADR sag
    # in the morning and creep up through the session.
    d["adr"] = (d["high"] - d["low"]).rolling(days).mean().shift(1)
    return d[["time", "open", "high", "low", "adr"]].reset_index(drop=True)


def today_open(lookup):
    """Open of the current (still forming) daily bar."""
    if lookup.empty:
        return None
    return float(lookup["open"].iloc[-1])


def adr_at(lookup, ts):
    """ADR in force at `ts`, using only daily bars that had fully closed before that
    day began (the pivot's own day is still forming, so it is excluded)."""
    day = pd.Timestamp(ts).normalize()
    # <= because the ADR column is already shifted to cover only completed prior bars,
    # so the row for `day` itself carries the 10 days that closed before it.
    prior = lookup[(lookup["time"] <= day) & lookup["adr"].notna()]
    if prior.empty:
        return None
    return float(prior["adr"].iloc[-1])
