# MCP servers

The repo's `.mcp.json` declares the MCP servers that Claude Code loads for this project.
The first time you open the repo in Claude Code, it asks you to approve them.

Both servers are run by NSE: https://www.nseindia.com/nse-mcp. The data is free and needs no registration.
NSE says it's for information and research only, not for real-time trading, commercial use or AI training.

| Server | Data | URL |
|---|---|---|
| `nse-cm-market` | Live cash market, 1 to 5 minute delay | `https://mcp.nseindia.in/cmmkt/mcp` |
| `nse-bhavcopy` | End-of-day history, 2-year window | `https://mcp.nseindia.in/bhavcopy/cm/mcp` |

## nse-cm-market: NSE CM Market Live

| | |
|---|---|
| URL | `https://mcp.nseindia.in/cmmkt/mcp` |
| Server | `cm-market-mcp` 1.0.0 |
| Transport | Streamable HTTP |
| Auth | None |
| Freshness | Stock quotes and index values refresh every minute; gainers and losers refresh every 5 minutes |

### Setup

Same as `nse-bhavcopy`: approve `nse-cm-market` when Claude Code prompts you. To add it manually:

```bash
claude mcp add --transport http nse-cm-market https://mcp.nseindia.in/cmmkt/mcp
```

Quick check:

```bash
curl -s -X POST https://mcp.nseindia.in/cmmkt/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"cm_get_stock_quote","arguments":{"symbol":"RELIANCE"}}}'
```

### Tools (18)

- **Quotes:** `cm_get_stock_quote` (`symbol`), `cm_get_index_quote` (`indexName`), `cm_get_live_indices` (`group`, `nameFilter`)
- **Stock lists by series:** `cm_get_equity_stocks`, `cm_get_sme_stocks`, `cm_get_bond_stocks`, `cm_get_call_auction_stocks` (`limit`, `symbolFilter`)
- **Gainers and losers:** `nse_get_market_movers` (`indexName`, `limit`), `nse_get_gainers`, `nse_get_losers` (`limit`), `cm_get_live_gainers`, `cm_get_live_losers` (raw, grouped by index), `cm_get_live_market_data` (`index`: `gainers` or `loosers`, which is NSE's spelling)
- **Summaries:** `cm_get_open_bell`, `cm_get_closing_bell`, `cm_get_market_wrap`
- **Freshness:** `cm_get_data_status`, `cm_get_allstocks_status`

### Limits

- The feed is delayed and is not tick data, so don't use it for order decisions. Live trading uses the broker feeds in `apex_terminal/app/services/data_ingestion/`.
- Call `cm_get_data_status` to see when the data was last refreshed.

## nse-bhavcopy: NSE end-of-day data

| | |
|---|---|
| URL | `https://mcp.nseindia.in/bhavcopy/cm/mcp` |
| Operator | National Stock Exchange of India Ltd. (the TLS certificate for `nseindia.in` is issued to NSE) |
| Transport | Streamable HTTP |
| Auth | None |
| Data | End-of-day OHLCV from official NSE Bhavcopy files, about 5,000 equities, 2-year window, plus NSE indices, India VIX and corporate actions |

### Setup

Nothing to install. Open the repo in Claude Code and approve `nse-bhavcopy` when prompted, then check that it connected:

```bash
claude mcp list            # nse-bhavcopy: ... ✔ Connected
claude mcp get nse-bhavcopy
```

To add it manually instead, for example in another folder:

```bash
claude mcp add --transport http nse-bhavcopy https://mcp.nseindia.in/bhavcopy/cm/mcp
```

Quick check without Claude:

```bash
curl -s -X POST https://mcp.nseindia.in/bhavcopy/cm/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_bulk_quote","arguments":{"symbols":["RELIANCE","TCS"]}}}'
```

### Tools

- **Stocks:** `get_bulk_quote`, `get_ltp_by_date`, `get_stock_history` (up to 3 months per call), `get_price_performance`, `get_52_week_high_low`, `get_volatility`, `moving_average`, `get_volume_analysis`, `compare_stocks`, `get_stock_vs_index`
- **Market:** `get_top_movers`, `get_top_by_volume`, `get_market_breadth`, `get_market_mood` (India VIX)
- **Indices:** `get_index_snapshot`, `get_index_history`, `get_index_performance`, `get_index_movers`, `get_index_valuation` (P/E, P/B, dividend yield), `compare_indices`
- **Lookup:** `nse_lookup_symbol`, `search_symbols`, `get_corporate_actions`
- **Server maintenance (don't use):** `force_gc`, `get_cache_status`

### Limits

- **End of day only.** The latest data is the previous trading day's close. For prices during the day, use `nse-cm-market`. Live trading and orders go through the broker integrations in `apex_terminal/app/services/` (Shoonya, Angel, Zerodha).
- **Prices aren't adjusted** for splits or bonuses. Check `get_corporate_actions` before comparing prices across a split.
- NSE marks the data as educational and research only, not investment advice.
