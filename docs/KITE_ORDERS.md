# Placing orders on Kite: what the app does and what you must set up

SEBI's retail-algo framework has applied in full since **1 Apr 2026**. Sources and details: `docs/research/india-market.md` §3, in the research PR.

## Handled in code
| Rule | How the app complies | Where |
|---|---|---|
| Kite rejects MARKET / SL-M orders without `market_protection` | Every MARKET exit sends `market_protection=-1` (Kite's automatic protection) | `apex_terminal/app/services/oms/kite_exec.py`, `oms/zerodha.py` |
| Kite allows at most 10 orders/second | Orders and cancels are paced to at most 8 per second | `kite_exec._pace` |
| An accepted request is not an executed order | Each exit's final status is read from `order_history`. Only `COMPLETE` is booked; `REJECTED`/`CANCELLED` raise `EXIT_FAILED`; still open after 5 s raises `EXIT_PENDING`. | `position_monitor.py`, `kill_switch.py` |
| Up to 10 orders/s needs no strategy registration | The app stays below that | — |

## You must do this before any real order
1. **Register a static IP** for this server in the Kite developer console. Order endpoints refuse other IPs; market data does not. You may change it at most once a week. See https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/static-ip
   - A home connection usually has a changing IP. Run the backend on a VPS with a fixed IP, or get a static IP from your ISP.
   - If it isn't registered, the app reports "Kite refused the order from this machine's IP…" on every exit.
2. **Sign the broker undertaking** for self-written algos ("tech-savvy" client, NSE circular of 20 Nov 2026), if Zerodha asks for it.
3. **Log in daily.** Kite access tokens expire every day.

## Still not done
- Nothing yet sends *entry* orders to Kite: the strategy is not wired to a broker.
- The API has no login, so keep the backend on 127.0.0.1.
- F&O orders above the freeze quantity are rejected. Auto-slicing is not implemented.
