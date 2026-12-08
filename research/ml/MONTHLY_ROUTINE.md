# Monthly routine: long-term momentum, orders placed by hand

**Strategy:** Momentum 12-1 + market filter + results check. See `docs/experiments/2026-12-08-longterm.md` and `2026-12-08-vs-index-funds.md`.

Nothing here places orders, so you need no broker API, static IP or algo registration. Research only, not investment advice.

| When | Command | What it does |
|---|---|---|
| A few times a day (cron, at most hourly) | `python news_watch.py` | Saves NSE announcements (official RSS feeds) for holdings and the top-30 momentum names, flagged RED / AMBER / GOOD |
| After the last trading day of the month | `python fetch.py && python monthly_report.py` | Writes `data/reports/<date>.md`: orders to place, reasons, warning signs, progress vs a Nifty 50 fund |
| After placing the orders in Kite (CNC, limit) | `python rebalance.py` | Records the month in the paper ledger (`--show` prints holdings) |

Example cron entry, every 2 hours from 9 AM to 9 PM on weekdays:
```
0 9-21/2 * * 1-5 cd /path/to/research/ml && /path/to/venv/bin/python news_watch.py >> data/news/cron.log 2>&1
```

**Limits:**
- The results check uses Yahoo's current statements. They often lack the year-ago quarter, and the check is not backtested.
- The news flags are keyword-based, so read the RED and AMBER items yourself.
- NSE's feeds only carry the current day, so the watcher has to run regularly.
