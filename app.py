"""
Local ORDERBLOCKS dashboard.

    python app.py     ->  http://127.0.0.1:5000

Serves the ORIGINAL (period-234) and CURRENT (period-34/12) trend for each pair on H4
and H1, recomputed from live MT5 data on every refresh -- so the semafor pivots always
reflect what the MT4 chart shows right now, repaints included.

Requires the MT5 terminal to be running and logged in.
"""
import threading
import time

from flask import Flask, jsonify, render_template

import alerts
import config
from dashboard_state import snapshot

app = Flask(__name__)

_lock = threading.Lock()
_cache = {"at": 0.0, "data": None}


def _fmt_price(v):
    if v is None:
        return None
    return f"{v:.5f}" if abs(v) < 100 else f"{v:.2f}"


def _pack(s):
    """Flatten one snapshot into what the template needs."""
    if "error" in s:
        return {"error": s["error"]}
    o = s["original_detail"]
    pending = s["current_pending"]
    out = {
        "original": s["original"],
        "current": s["current"],
        "aligned": s["aligned"],
        "stale": bool(o.get("stale")),
        "last_bar": str(s["last_bar"]),
        "last_close": _fmt_price(s["last_close"]),
        "adr_pips": round(s["adr_pips"], 1) if s.get("adr_pips") else None,
        "day_move_pips": round(s["day_move_pips"], 1) if s.get("day_move_pips") is not None else None,
        "adr_used": round(s["adr_used"], 2) if s.get("adr_used") is not None else None,
        "adr_complete": s.get("adr_complete", False),
        "pf1": str(o["pivot_time"]),
        "breaker": _fmt_price(o["breaker"]),
        "confirmed": str(o["confirm_time"]),
        "watching": None,
    }
    # Split feed-sensitivity warnings onto the cell each one affects.
    ties = s.get("ties") or []
    fmt = (lambda t: f"This pivot ({t['time']}) beat {t['alt_time']} by only {t['pips']} pips. "
                     f"On a slightly different price feed the pivot could sit on the other "
                     f"candle, which would change this reading. Worth checking the chart.")
    out["tie_original"] = [fmt(t) for t in ties if t["what"].startswith("ORIGINAL")]
    out["tie_current"] = [fmt(t) for t in ties if not t["what"].startswith("ORIGINAL")]
    if pending:
        out["watching"] = {
            "level": _fmt_price(pending["ob_level"]),
            "needs": "1 candle" if pending["rule"] == "revert" else "2 candles",
            "beyond": "above" if pending["would_become"] == "BULLISH" else "below",
            "would_become": pending["would_become"],
        }
    return out


def build_state():
    rows = []
    for group, sym, label in config.INSTRUMENTS:
        entry = {"symbol": sym, "label": label, "group": group, "tf": {}}
        for tf in config.TIMEFRAMES:
            try:
                entry["tf"][tf] = _pack(snapshot(sym, tf))
            except Exception as exc:  # a dead MT5 connection shouldn't blank the page
                entry["tf"][tf] = {"error": str(exc)}
        vals = [entry["tf"][tf].get(k) for tf in config.TIMEFRAMES
                for k in ("original", "current")]
        entry["all_aligned"] = all(v == "BULLISH" for v in vals) or all(v == "BEARISH" for v in vals)
        # ADR is a per-symbol daily figure, identical across timeframes.
        base = next((entry["tf"][tf] for tf in config.TIMEFRAMES
                     if entry["tf"][tf].get("adr_pips")), {})
        entry["adr_pips"] = base.get("adr_pips")
        entry["day_move_pips"] = base.get("day_move_pips")
        entry["adr_used"] = base.get("adr_used")
        entry["adr_complete"] = base.get("adr_complete", False)
        rows.append(entry)
    return {
        "rows": rows,
        "timeframes": config.TIMEFRAMES,
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def get_state(force=False):
    with _lock:
        if force or _cache["data"] is None or (time.time() - _cache["at"]) > config.CACHE_SECONDS:
            _cache["data"] = build_state()
            _cache["at"] = time.time()
        return _cache["data"]


def _alert_loop():
    """Refresh on a schedule and fire alerts, independent of any open browser tab.
    Without this, a closed dashboard would mean no alerts at all."""
    while True:
        try:
            state = get_state(force=True)
            alerts.evaluate(state)
        except Exception as exc:
            print(f"[alerts] refresh failed: {exc}")
        time.sleep(config.BACKGROUND_REFRESH_SECONDS)


@app.route("/")
def dashboard():
    return render_template("dashboard.html", refresh=config.REFRESH_SECONDS)


@app.route("/api/state")
def api_state():
    return jsonify(get_state())


if __name__ == "__main__":
    if config.ALERTS_ENABLED:
        token, _ = alerts.credentials()
        print("[alerts] enabled" if token else
              "[alerts] no credentials found - alerts disabled until "
              "telegram_config.json is filled in")
        threading.Thread(target=_alert_loop, daemon=True).start()
    app.run(host=config.HOST, port=config.PORT, debug=False)
