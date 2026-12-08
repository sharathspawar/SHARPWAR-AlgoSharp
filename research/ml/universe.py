"""
Training universe: ~110 large, liquid NSE stocks (roughly NIFTY 100 as of late 2026) + NIFTY 50.

SURVIVORSHIP BIAS: this is *today's* list of large caps, so stocks that fell out of the index
or were delisted are missing and history looks better than it was. Absolute backtest returns
are therefore optimistic; the model is judged mainly on *relative* measures (IC, top-K vs the
equal-weight universe), which share the same bias. Replace with point-in-time NIFTY 200
membership (docs/research/qlib.md §10.2 step 7) before trusting absolute numbers.
"""

STOCKS = [
    "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY", "HINDUNILVR", "ITC", "SBIN", "BHARTIARTL",
    "KOTAKBANK", "LT", "AXISBANK", "ASIANPAINT", "MARUTI", "HCLTECH", "SUNPHARMA", "TITAN",
    "ULTRACEMCO", "BAJFINANCE", "NESTLEIND", "WIPRO", "ONGC", "NTPC", "POWERGRID", "TATASTEEL",
    "JSWSTEEL", "M&M", "ADANIENT", "ADANIPORTS", "COALINDIA", "BAJAJFINSV", "TECHM", "GRASIM",
    "HINDALCO", "DIVISLAB", "DRREDDY", "CIPLA", "BRITANNIA", "EICHERMOT", "HEROMOTOCO",
    "BAJAJ-AUTO", "APOLLOHOSP", "TATACONSUM", "SBILIFE", "HDFCLIFE", "INDUSINDBK", "BPCL", "UPL",
    "SHREECEM", "TATAPOWER", "VEDL", "BEL", "HAL", "IOC", "GAIL", "DLF", "PIDILITIND", "SIEMENS",
    "DABUR", "GODREJCP", "HAVELLS", "AMBUJACEM", "ACC", "BANKBARODA", "PNB", "CANBK",
    "ICICIPRULI", "ICICIGI", "SBICARD", "MARICO", "COLPAL", "BERGEPAINT", "LUPIN", "AUROPHARMA",
    "BIOCON", "TORNTPHARM", "ZYDUSLIFE", "MUTHOOTFIN", "CHOLAFIN", "SRF", "PIIND", "NAUKRI",
    "INDIGO", "TRENT", "JINDALSTEL", "SAIL", "NMDC", "HINDPETRO", "PETRONET", "MOTHERSON",
    "BOSCHLTD", "TVSMOTOR", "ASHOKLEY", "INDHOTEL", "IRCTC", "PAGEIND", "BHEL", "RECLTD", "PFC",
    "TATACOMM", "LTIM", "MPHASIS", "PERSISTENT", "COFORGE", "ADANIGREEN", "SUZLON", "RVNL", "NHPC",
]

BENCHMARK = "^NSEI"  # NIFTY 50 on Yahoo


def yahoo_ticker(symbol: str) -> str:
    return f"{symbol}.NS"
