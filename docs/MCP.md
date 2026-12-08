# MCP servers

The repo's `.mcp.json` declares the MCP servers that Claude Code loads for this project.
The first time you open the repo in Claude Code, it asks you to approve them.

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

- **End of day only.** The latest data is the previous trading day's close. Live quotes and orders go through the broker integrations in `apex_terminal/app/services/` (Shoonya, Angel, Zerodha).
- **Prices aren't adjusted** for splits or bonuses. Check `get_corporate_actions` before comparing prices across a split.
- NSE marks the data as educational and research only, not investment advice.
