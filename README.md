<div align="center">

# AlgoSharp

**An honest, open-source trading research terminal for the Indian stock market (NSE).**
Live NSE data, a backtester with real Indian costs, SEBI-aware order handling, paper trading,
and a monthly momentum routine. It tells you the truth about a strategy *before* you risk money.

[![CI](https://github.com/sharathspawar/SHARPWAR-AlgoSharp/actions/workflows/ci.yml/badge.svg)](https://github.com/sharathspawar/SHARPWAR-AlgoSharp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)
![Node 18+](https://img.shields.io/badge/Node-18%2B-brightgreen)
![Windows | macOS | Linux](https://img.shields.io/badge/runs%20on-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![Paper trading by default](https://img.shields.io/badge/default-paper%20trading%20only-orange)

<img src="docs/images/dashboard.png" alt="AlgoSharp dashboard: live NSE indices, watchlist, four charts, order ticket" width="900">

</div>

---

## Why AlgoSharp?

Most trading bots you find online show a beautiful backtest and no costs. AlgoSharp does the opposite.

| | Typical bot repo | AlgoSharp |
|---|---|---|
| Costs | Ignored | **Every NSE charge modelled**: brokerage, STT, exchange fees, SEBI fee, stamp duty, GST, DP charges, slippage (₹82.68 on a ₹1L intraday round trip) |
| Backtest fills | Same candle as the signal (look-ahead) | **Next candle's open**; intrabar stops checked worst path first; gaps through stops fill at the open |
| Results | Only the winners | **Everything published, including what failed** ([docs/experiments](docs/experiments)) |
| Broker rules | Plain market orders | **SEBI retail-algo aware**: Kite market protection, order pacing, confirmed fills, static-IP guidance |
| Safety | Live by default | **Paper-only by default**: one master switch, a real kill switch, daily-loss and trade-count limits |
| Benchmark | None | Every strategy is compared with **simply buying an index fund** |

> **What we found:** the original intraday strategy *loses* money after costs (−20% in 60 days, edge −7.7 bp/trade before charges).
> A monthly momentum strategy does well in backtests but only roughly matches a Midcap 150 index fund after tax in real 2021–26 data.
> We publish this because knowing it is worth more than a pretty equity curve. Read: [events & trade frequency](docs/experiments/2026-12-08-events-and-trade-frequency.md) ·
> [long-term](docs/experiments/2026-12-08-longterm.md) · [vs index funds](docs/experiments/2026-12-08-vs-index-funds.md)

## Features

- 📈 **Trading terminal**: React dashboard with live NSE indices, watchlist, market scanner, multi-chart layout (5s → 1D), order ticket, kill switch.
- 🇮🇳 **Free Indian market data**:
  - NSE public data (delayed quotes, daily history, top movers)
  - Angel One SmartAPI (free) for intraday candles and live ticks
  - official NSE RSS feeds for announcements
- 🧪 **Backtester** (`apex_terminal/app/services/backtest`):
  - replays the *same* strategy code that runs live, with a simulated clock
  - Indian costs, MIS/CNC rules, honest metrics (Sharpe with standard error, drawdown, break-even cost)
- 📝 **Paper trading**: the live strategy on live data with simulated fills and broker-side stops, plus daily-loss and trade-count limits.
- 🔬 **Research toolkit** (`research/ml`):
  - Qlib's Alpha158 features, LightGBM with purged walk-forward validation
  - long-term strategy studies, index-fund comparisons, score-component analysis
- 🗓️ **Monthly momentum routine**:
  - one report a month: what to buy and sell, why, and NSE warning signs (SEBI action, pledges, auditor exits…)
  - progress against a Nifty 50 index fund
  - you place the orders by hand, so you need no API subscription or static IP
- 🛡️ **Safety first**:
  - `LIVE_TRADING_ENABLED=false` by default
  - SEBI-compliant exits with confirmed fills
  - a cross-site request guard on the local API
- 📚 **Knowledge base**: [what we learned from Qlib, ML for Trading and FinRL, plus Indian market rules](docs/research/README.md) (costs, sessions, SEBI algo rules, data licensing).

## Quick start (Windows, macOS, Linux)

You need **[Python 3.11+](https://www.python.org/downloads/)**, **[Node.js 18+](https://nodejs.org/)** and **[git](https://git-scm.com/)**.

```bash
git clone https://github.com/sharathspawar/SHARPWAR-AlgoSharp.git
cd SHARPWAR-AlgoSharp
python algosharp.py setup     # Windows: py algosharp.py setup · macOS/Linux: python3 algosharp.py setup
python algosharp.py start     # opens http://127.0.0.1:8000
```

That's it. `setup` creates a private Python environment (`.venv`), installs everything, builds the dashboard and creates `.env` files from the templates. `start` runs the app on one port, with a built-in scheduler, so you need no cron or Task Scheduler.

| Command | What it does |
|---|---|
| `python algosharp.py setup [--with-ai]` | Install everything (add `--with-ai` for the optional AI copilot) |
| `python algosharp.py start` | Run the terminal at http://127.0.0.1:8000, plus NSE news every 2 h and the monthly report |
| `python algosharp.py report` | This month's momentum report: orders to place by hand, reasons, warnings, progress |
| `python algosharp.py news` | Check NSE announcements for your stocks now |
| `python algosharp.py rebalance [--show]` | Record the month in the paper ledger / show holdings |
| `python algosharp.py test` | Run the offline test suite (138 tests) and the dashboard build |
| `python algosharp.py doctor` | Check the installation and whether live trading is on |

## Configuration

Everything works **without any keys**: NSE data, the backtester on downloaded data, the research toolkit and the monthly report. Optional keys go in `apex_terminal/.env`; never commit it.

| Key | For | Cost |
|---|---|---|
| `ANGEL_API_KEY`, `ANGEL_CLIENT_CODE`, `ANGEL_MPIN`, `ANGEL_TOTP_SECRET` | Intraday charts (1m–1H, 5s/15s), live ticks, automatic paper trading. The backend logs in every morning by itself. | Free ([Angel One SmartAPI](https://smartapi.angelone.in)) |
| `LIVE_TRADING_ENABLED=true` | Allow real orders through Kite. **Read [docs/KITE_ORDERS.md](docs/KITE_ORDERS.md) first**: you need a registered static IP and must follow SEBI's retail-algo rules. | Kite Connect is paid |
| `EVENT_FILTER=true` | Skip new entries on RBI / CPI / results days | Free |

## How it's organised

```
algosharp.py          one-command launcher (setup / start / report / test / doctor)
apex_terminal/        FastAPI backend: data services, strategies, backtester, paper trading, risk, broker exits
apex-terminal/        React + TypeScript dashboard (served by the backend after `setup`)
research/ml/          research toolkit: features, models, long-term studies, monthly report, NSE news watcher
docs/research/        knowledge base: Qlib, ML4T, FinRL, Indian market rules
docs/experiments/     every experiment and its results, including the ones that failed
```

## Data and licensing notes

- **NSE public data** is used for display only. **NSE's terms forbid training AI models on it**, so the models here use other sources.
- **Yahoo Finance** data is downloaded to your machine for personal research. It isn't committed or redistributed.
- **Angel One / Kite** data is for your personal, non-commercial use under their terms.
- **The NSE announcement watcher** reads NSE's official RSS feeds at a polite rate.

## Disclaimer

AlgoSharp is **research and educational software, not investment advice**. The authors are not SEBI-registered advisers.
Backtests are not predictions; markets can lose you money. Real orders are **off by default**. If you turn them on, you are responsible for complying with SEBI's rules and your broker's terms, and for every order placed.

## Contributing

Issues and pull requests are welcome, especially:
- point-in-time NSE index membership
- legitimately sourced historical quarterly results
- more broker adapters
- tests

Please keep the house rules:
- costs in every result
- no look-ahead
- publish failures too

If this saved you from a strategy that would have lost money, **⭐ star the repo** so others can find it.

## Buy me a chai

AlgoSharp is free, and everything in it stays free. If it helped you and you want to say thanks, you can send a chai by UPI. Only if you want to. It is a thank-you for the software, not a payment for investment advice.

<img src="docs/upi.png" width="180" alt="QR code for the UPI ID sharathspawar@oksbi">

UPI ID: `sharathspawar@oksbi`

## License

[MIT](LICENSE) © 2026 sharathspawar and contributors
