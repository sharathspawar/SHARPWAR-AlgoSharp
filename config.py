# AlgoSharp — Configuration
# Zerodha Kite Connect credentials
API_KEY = ""        # Fill after creating Kite Connect app
API_SECRET = ""     # Fill after creating Kite Connect app
ACCESS_TOKEN = ""   # Auto-generated at login

# Watchlist — primary trading universe
# Sectors covered: EV/Tech, Energy PSU, Defence, Metal, Banking, IT
WATCHLIST = [
    # EV / High-growth (T3 — high ATR, high risk)
    "ATHERENERG",   # ATR 5.0%, Beta 2.20 — relative strength leader
    "OLAELEC",      # ATR 4.5%, Beta 2.10 — EV narrative
    # Energy PSU (mix of T1/T2/T3)
    "COALINDIA",    # ATR 2.1%, Beta 1.38 — T1, PSU safe play
    "ONGC",         # ATR 2.2%, Beta 1.42 — T1, oil price linkage
    "SUZLON",       # ATR 4.5%, Beta 2.15 — T3, wind order catalyst
    "TATAPOWER",    # ATR 2.8%, Beta 1.75 — T2, renewable + EV
    # Defence (T1/T2)
    "BEL",          # ATR 2.6%, Beta 1.70 — T1, defence order newsflow
    "HAL",          # ATR 2.5%, Beta 1.68 — T1, defence contracts
    "RVNL",         # ATR 3.5%, Beta 1.90 — T2, railway PSU high retail
    # Metal (T1)
    "TATASTEEL",    # ATR 2.8%, Beta 1.82 — T1, LME iron ore play
    # Auto (T1 — added from Power 100)
    "TATAMOTORS",   # ATR 2.9%, Beta 1.80 — T1, JLR news, monthly sales
    # Banking
    "SBIN",         # ATR 2.1%, Beta 1.45 — T1, PSU bank leader
    "FEDERALBNK",   # ATR 2.5%, Beta 1.62 — T2, private mid bank
    # IT — activate when USDINR > 95
    "WIPRO",        # ATR 1.6%, Beta 1.10 — T1, IT earnings play
    "HCLTECH",      # ATR 1.7%, Beta 1.15 — T1, revenue guidance
]

# Sector map — used to apply USDINR and sector-momentum boosts in signals
SECTOR_MAP = {
    "WIPRO": "IT", "HCLTECH": "IT", "INFOSYS": "IT", "TCS": "IT",
    "BEL": "Defence", "BHEL": "Defence", "RVNL": "Defence", "COCHINSHIP": "Defence", "HAL": "Defence",
    "COALINDIA": "Energy", "ONGC": "Energy", "NHPC": "Energy", "SUZLON": "Energy",
    "TATAPOWER": "Energy", "ADANIPOWER": "Energy", "NTPC": "Energy",
    "TATASTEEL": "Metal", "SAIL": "Metal", "VEDL": "Metal", "HINDCOPPER": "Metal",
    "SBIN": "Banking", "FEDERALBNK": "Banking", "BANKBARODA": "Banking", "AXISBANK": "Banking",
    "TATAMOTORS": "Auto", "MARUTI": "Auto", "BAJAJ-AUTO": "Auto",
    "ADANIENT": "Infra", "ADANIPORTS": "Infra", "RVNL": "Infra",
    "ATHERENERG": "EV", "OLAELEC": "EV",
}

# Stock metadata — Tier and catalyst only. ATR% and Beta are computed LIVE from
# 60-day daily returns vs NIFTY50 — do NOT hardcode them here.
# Tier: T1=Large (safest liquidity/exit), T2=Mid, T3=Small (highest risk)
STOCK_UNIVERSE = {
    # sym:       (tier,  catalyst)
    "SBIN":       ("T1", "RBI policy, macro news"),
    "HDFCBANK":   ("T1", "VWAP scalps, credit events"),
    "ICICIBANK":  ("T1", "Banking sector rallies"),
    "AXISBANK":   ("T1", "High beta private bank, earnings"),
    "INDUSINDBK": ("T1", "Volatile on credit/management news"),
    "TATAMOTORS": ("T1", "JLR news, monthly sales data"),
    "RELIANCE":   ("T1", "Jio IPO newsflow, sector moves"),
    "ADANIENT":   ("T1", "Highest Nifty ATR, airport/data centre"),
    "ADANIPORTS": ("T1", "Group news, strong F&O"),
    "ONGC":       ("T1", "Oil price, budget/subsidy news"),
    "TATASTEEL":  ("T1", "LME iron ore/HRC, affordable high ATR"),
    "JSWSTEEL":   ("T1", "Domestic steel demand, LME moves"),
    "VEDL":       ("T1", "Multi-commodity, dividend newsflow"),
    "HINDALCO":   ("T1", "Aluminium + Novelis, global commodity"),
    "COALINDIA":  ("T1", "Coal pricing, allocation policy, PSU"),
    "BEL":        ("T1", "Defence order newsflow, budget"),
    "HAL":        ("T1", "Defence contracts, export deals"),
    "WIPRO":      ("T1", "IT earnings, US tech correlation"),
    "HCLTECH":    ("T1", "Revenue guidance, results day"),
    "ZOMATO":     ("T1", "Blinkit/growth data, high beta tech"),
    "FEDERALBNK": ("T2", "Private bank, results days active"),
    "BANKBARODA": ("T2", "PSU bank, chart patterns"),
    "SAIL":       ("T2", "High beta PSU metal, LME days"),
    "HINDCOPPER": ("T2", "Copper price, defence/EV demand"),
    "ADANIPOWER": ("T2", "Power demand, group news"),
    "TATAPOWER":  ("T2", "Renewable energy, EV charging"),
    "RECLTD":     ("T2", "Power lending, budget capex"),
    "PFC":        ("T2", "Infra lending PSU, mirrors REC"),
    "RVNL":       ("T2", "Railway PSU, order announcements"),
    "IRFC":       ("T2", "Railway capex, budget allocation"),
    "INOXWIND":   ("T2", "Wind orders trigger 5-8% moves"),
    "IREDA":      ("T3", "Green energy lending, retail frenzy"),
    "SUZLON":     ("T3", "Wind orders, 5-10% days possible"),
    "COCHINSHIP": ("T3", "Naval orders, defence export"),
    "GARDENREACH":("T3", "Naval shipbuilding, very reactive"),
    "HFCL":       ("T3", "BharatNet orders, 5G theme"),
    "TITAGARH":   ("T3", "Metro/railway wagon orders, PLI"),
    "NHPC":       ("T2", "Hydropower PSU, green energy policy"),
    "ATHERENERG": ("T3", "EV leader IPO, institutional accumulation"),
    "OLAELEC":    ("T3", "EV narrative, retail driven spikes"),
    "BHEL":       ("T2", "Power/capex PSU, defence crossover"),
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
