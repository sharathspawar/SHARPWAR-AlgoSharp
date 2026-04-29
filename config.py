# AlgoSharp — Configuration
# Zerodha Kite Connect credentials
API_KEY = ""        # Fill after creating Kite Connect app
API_SECRET = ""     # Fill after creating Kite Connect app
ACCESS_TOKEN = ""   # Auto-generated at login

# Watchlist — primary trading universe
# Sectors covered: EV/Tech, Energy PSU, Defence, Metal, Banking, IT
WATCHLIST = [
    # EV / High-growth
    "ATHERENERG",   # Relative strength leader
    "OLAELEC",      # EV narrative, dual-list stock (vol+gainer)
    # Energy PSU
    "COALINDIA",
    "ONGC",
    "NHPC",
    "SUZLON",
    "TATAPOWER",
    # Defence — new sector added from NSE live data
    "BEL",          # Defence electronics, consistent intraday mover
    "BHEL",         # Power/capex PSU, defence crossover
    "RVNL",         # Railway PSU, high retail following
    # Metal
    "TATASTEEL",
    # Banking
    "SBIN",
    "FEDERALBNK",   # Dual-list today (vol+gainer), private bank mid-cap
    # IT — active when USDINR > 95
    "WIPRO",
    "HCLTECH",
]

# Sector map — used to apply USDINR and sector-momentum boosts in signals
SECTOR_MAP = {
    "WIPRO": "IT", "HCLTECH": "IT", "INFOSYS": "IT", "TCS": "IT",
    "BEL": "Defence", "BHEL": "Defence", "RVNL": "Defence", "COCHINSHIP": "Defence",
    "COALINDIA": "Energy", "ONGC": "Energy", "NHPC": "Energy", "SUZLON": "Energy", "TATAPOWER": "Energy",
    "TATASTEEL": "Metal", "SAIL": "Metal", "VEDL": "Metal",
    "SBIN": "Banking", "FEDERALBNK": "Banking", "BANKBARODA": "Banking",
}

# Risk management
CAPITAL = 10000             # Total trading capital (INR)
MAX_RISK_PER_TRADE = 200    # Max loss per trade (INR)
MAX_DAILY_LOSS = 500        # Bot stops if total loss hits this
MAX_TRADES_PER_DAY = 5      # Max number of trades per day
RISK_REWARD_RATIO = 1.5     # Minimum R:R before entering trade

# Timing
MARKET_OPEN = "09:15"
TRADE_START = "09:30"       # Don't trade in first 15 mins
ENTRY_CUTOFF_TIME = "13:30" # Lesson: no new entries after 1:30 PM — not enough time to recover
SQUARE_OFF_TIME = "15:10"   # Hard exit all positions
MARKET_CLOSE = "15:30"
SCAN_INTERVAL = 60          # Scan every 60 seconds

# Gap-up filter (Lesson: gap-up stocks dump in first 30 min — avoid)
GAP_UP_THRESHOLD = 0.012    # Skip momentum-buy if open > 1.2% above prev close
GAP_UP_WAIT_MINS = 30       # Allow entry after this many minutes post-open

# Sell wall & stagnation exit (Lesson: growing sell wall = exit, dead trade = exit)
SELL_WALL_GROW_LIMIT = 3    # Exit if sell_quantity grows for this many consecutive checks
STAGNANT_CHECKS_LIMIT = 6   # Exit if price hasn't moved 30% toward target in 6 checks

# Market context — update manually at start of each day
# Source: NSE website (VIX), broker terminal (USDINR)
VIX_LEVEL = 18.0            # India VIX — elevated (>18) means 2–5% moves on high-beta stocks
USDINR = 96.0               # When >95, IT stocks get scoring boost
VIX_HIGH_THRESHOLD = 18.0   # Above this: widen targets, tighten SL, boost confidence threshold
USDINR_IT_THRESHOLD = 95.0  # Above this: add bonus to IT stock signals

# Analysis settings
HISTORICAL_DAYS = 90        # Days of daily candles for S/D zones
INTRADAY_CANDLES = 75       # 5-min candles for today (6.25 hrs)

# Product type
PRODUCT = "MIS"             # Intraday only
EXCHANGE = "NSE"
