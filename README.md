# Order-Block Trend Dashboard

A live web dashboard that shows the higher-timeframe trend for **31 instruments (28 forex pairs plus gold, silver and US oil) on one screen**. It is computed from MetaTrader 5 price data and refreshed automatically, with Telegram alerts when a trend changes.

It replaces flipping through 60+ charts (31 instruments × 2 timeframes) with a single page that answers three questions for every pair: which way is the trend, has the price already used up its normal daily range, and what level would change the picture.

![Dashboard, commodities and majors](images/dashboard_1.png)

![Dashboard, crosses](images/dashboard_2.png)

## What each row shows

| Column | Meaning |
|---|---|
| **ADR / Today** | Average daily range (last 10 trading days) in pips, and how much of it today's move has already used |
| **H4 and H1, Original** | The structural trend from long-period swing pivots and their order blocks |
| **H4 and H1, Current** | The shorter-term trend from faster pivots, which can depart from the original and return to it |
| **H4 and H1, Watching** | The order-block level that would flip the current trend, and how many candle closes beyond it are needed |

A highlighted row means all four trend readings agree. The **aligned only** filter shows just those pairs. A **feed?** badge appears when a pivot won its candle by under one pip, a sign that a different broker's price feed could give a different reading.

## How it works

```
MT5 terminal ──► mt5_data.py ──► trend engine ──► app.py (Flask) ──► dashboard.html
                 H1 bars,         pivots, order    /api/state JSON     auto-refresh
                 H4 resampled     blocks, trend    + background loop   every 90 s
                                  state machine        │
                                                       └──► Telegram alerts
```

- **Data layer (`mt5_data.py`).** Pulls H1 history per symbol and builds H4 bars by resampling on each symbol's real session start. MT5's own H4 bars are aligned to midnight, which is wrong for metals with a daily maintenance break and would shift every candle by an hour. Only closed candles are used.
- **ADR (`adr.py`).** Average daily range over the last 10 completed daily bars, converted to pips per instrument.
- **Web app (`app.py`).** A Flask server with one JSON endpoint and a 45-second cache, so a refresh doesn't re-query all 31 symbols. Errors are caught per symbol, so one bad feed never blanks the page.
- **Alerts.** A background thread re-computes every 5 minutes, even with no browser open, and sends a Telegram message when a trend flips or a pair becomes fully aligned.

## What is in this repository

This repository shows the data layer, the web app, the configuration and the front end. **The trend engine is not published**, because the dashboard is a commercial tool. That covers the pivot detection, the order-block and breaker logic, the trend state machine and the alert rules. The code here will not run on its own without it.

## Tools

Python, Flask, pandas, MetaTrader5 Python API, HTML, CSS and JavaScript, Telegram Bot API.

---
Meghana Holemadlu Murthy · [LinkedIn](https://www.linkedin.com/in/meghanahm/)
