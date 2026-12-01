"""Dashboard configuration."""

# Displayed in this order. `symbol` is the MT5 symbol on the broker; `label` is what the
# dashboard shows. FX symbols are the pair without the slash plus a "p" suffix.
INSTRUMENTS = [
    ("Commodities", "XAUUSDp", "XAU/USD"),
    ("Commodities", "XAGUSDp", "XAG/USD"),
    ("Commodities", "WTI",     "WTI / US OIL"),

    ("Forex", "EURUSDp", "EUR/USD"),
    ("Forex", "GBPUSDp", "GBP/USD"),
    ("Forex", "AUDUSDp", "AUD/USD"),
    ("Forex", "NZDUSDp", "NZD/USD"),
    ("Forex", "USDJPYp", "USD/JPY"),
    ("Forex", "USDCHFp", "USD/CHF"),
    ("Forex", "USDCADp", "USD/CAD"),

    ("Forex", "EURGBPp", "EUR/GBP"),
    ("Forex", "EURJPYp", "EUR/JPY"),
    ("Forex", "EURCHFp", "EUR/CHF"),
    ("Forex", "EURCADp", "EUR/CAD"),
    ("Forex", "EURAUDp", "EUR/AUD"),
    ("Forex", "EURNZDp", "EUR/NZD"),
    ("Forex", "GBPJPYp", "GBP/JPY"),
    ("Forex", "GBPCHFp", "GBP/CHF"),
    ("Forex", "GBPCADp", "GBP/CAD"),
    ("Forex", "GBPAUDp", "GBP/AUD"),
    ("Forex", "GBPNZDp", "GBP/NZD"),
    ("Forex", "AUDJPYp", "AUD/JPY"),
    ("Forex", "AUDCHFp", "AUD/CHF"),
    ("Forex", "AUDCADp", "AUD/CAD"),
    ("Forex", "AUDNZDp", "AUD/NZD"),
    ("Forex", "NZDJPYp", "NZD/JPY"),
    ("Forex", "NZDCHFp", "NZD/CHF"),
    ("Forex", "NZDCADp", "NZD/CAD"),
    ("Forex", "CADJPYp", "CAD/JPY"),
    ("Forex", "CADCHFp", "CAD/CHF"),
    ("Forex", "CHFJPYp", "CHF/JPY"),
]

PAIRS = [sym for _, sym, _ in INSTRUMENTS]
LABELS = {sym: label for _, sym, label in INSTRUMENTS}
GROUPS = [g for g, _, _ in INSTRUMENTS]

TIMEFRAMES = ["H4", "H1"]

# How long a computed snapshot is reused before recomputing.
CACHE_SECONDS = 45

# How often the browser re-polls the API.
REFRESH_SECONDS = 90

HOST = "127.0.0.1"
PORT = 5000

# --- Telegram alerts -------------------------------------------------------------
# Credentials live in telegram_config.json (or TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID),
# never in this file.
ALERTS_ENABLED = True

# ORIGINAL flips are rare and structural, so both timeframes are worth hearing about.
ALERT_ORIGINAL_TIMEFRAMES = ["H4", "H1"]

# CURRENT flips are far more frequent -- H1 especially. Start with H4 only; add "H1"
# here if you find you want the extra detail.
ALERT_CURRENT_TIMEFRAMES = ["H4"]

# Fire when a pair goes from not-aligned to all four readings agreeing.
ALERT_ON_ALIGNMENT = True

# Server-side refresh that drives alerts, independent of whether a browser is open.
BACKGROUND_REFRESH_SECONDS = 300

# A semafor pivot is a winner-takes-all pick between competing extremes. When the runner
# up is within this many pips, the pivot could sit on a different candle on a different
# price feed (MT4 vs MT5), so the row is flagged as worth confirming against the chart.
NEAR_TIE_PIPS = 1.0
