# AlgoSharp — Configuration
# Zerodha Kite Connect credentials
API_KEY = ""        # Fill after creating Kite Connect app
API_SECRET = ""     # Fill after creating Kite Connect app
ACCESS_TOKEN = ""   # Auto-generated at login

# Watchlist — 10 stocks to monitor
WATCHLIST = [
    "NHPC",
    "ONGC",
    "COALINDIA",
    "SUZLON",
    "TATAPOWER",
    "TATASTEEL",
    "BANKBARODA",
    "IRFC",
    "TATAMOTORS",
    "SBIN",
]

# Risk management
CAPITAL = 10000             # Total trading capital (INR)
MAX_RISK_PER_TRADE = 200    # Max loss per trade (INR)
MAX_DAILY_LOSS = 500        # Bot stops if total loss hits this
MAX_TRADES_PER_DAY = 5      # Max number of trades per day
RISK_REWARD_RATIO = 1.5     # Minimum R:R before entering trade

# Timing
MARKET_OPEN = "09:15"
TRADE_START = "09:30"       # Don't trade in first 15 mins
SQUARE_OFF_TIME = "15:10"   # Hard exit all positions
MARKET_CLOSE = "15:30"
SCAN_INTERVAL = 60          # Scan every 60 seconds

# Analysis settings
HISTORICAL_DAYS = 90        # Days of daily candles for S/D zones
INTRADAY_CANDLES = 75       # 5-min candles for today (6.25 hrs)

# Product type
PRODUCT = "MIS"             # Intraday only
EXCHANGE = "NSE"
