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

# Stock universe — ATR% (avg daily range) and Beta from NSE Power 100 data (Apr 2026)
# Use for: position sizing, signal scoring, setting realistic targets
# Tier: T1=Large (safest exit), T2=Mid (higher ATR), T3=Small (highest beta/risk)
STOCK_UNIVERSE = {
    # sym:  (atr_pct, beta, tier, trade_edge_trigger)
    "SBIN":       (2.1, 1.45, "T1", "RBI policy, macro news"),
    "HDFCBANK":   (1.6, 1.18, "T1", "VWAP scalps, credit events"),
    "ICICIBANK":  (1.8, 1.25, "T1", "Banking sector rallies"),
    "AXISBANK":   (2.0, 1.35, "T1", "High beta private bank, earnings"),
    "INDUSINDBK": (2.8, 1.75, "T1", "Volatile on credit/management news"),
    "TATAMOTORS": (2.9, 1.80, "T1", "JLR news, monthly sales data"),
    "RELIANCE":   (1.6, 1.15, "T1", "Jio IPO newsflow, sector moves"),
    "ADANIENT":   (3.5, 2.05, "T1", "Highest Nifty ATR, airport/data centre"),
    "ADANIPORTS": (2.5, 2.05, "T1", "Group news, strong F&O"),
    "ONGC":       (2.2, 1.42, "T1", "Oil price, budget/subsidy news"),
    "TATASTEEL":  (2.8, 1.82, "T1", "LME iron ore/HRC, affordable high ATR"),
    "JSWSTEEL":   (2.6, 1.75, "T1", "Domestic steel demand, LME moves"),
    "VEDL":       (3.0, 1.95, "T1", "Multi-commodity, dividend newsflow"),
    "HINDALCO":   (2.4, 1.65, "T1", "Aluminium + Novelis, global commodity"),
    "COALINDIA":  (2.1, 1.38, "T1", "Coal pricing, allocation policy, PSU"),
    "BEL":        (2.6, 1.70, "T1", "Defence order newsflow, budget"),
    "HAL":        (2.5, 1.68, "T1", "Defence contracts, export deals"),
    "WIPRO":      (1.6, 1.10, "T1", "IT earnings, US tech correlation"),
    "HCLTECH":    (1.7, 1.15, "T1", "Revenue guidance, results day"),
    "ZOMATO":     (3.2, 1.92, "T1", "Blinkit/growth data, high beta tech"),
    "FEDERALBNK": (2.5, 1.62, "T2", "Private bank, results days active"),
    "BANKBARODA": (2.9, 1.78, "T2", "PSU bank, chart patterns"),
    "SAIL":       (3.1, 1.88, "T2", "High beta PSU metal, LME days"),
    "HINDCOPPER": (4.0, 2.10, "T2", "Copper price, defence/EV demand"),
    "ADANIPOWER": (3.5, 2.05, "T2", "Power demand, group news"),
    "TATAPOWER":  (2.8, 1.75, "T2", "Renewable energy, EV charging"),
    "RECLTD":     (3.0, 1.85, "T2", "Power lending, budget capex"),
    "PFC":        (3.1, 1.88, "T2", "Infra lending PSU, mirrors REC"),
    "RVNL":       (3.5, 1.90, "T2", "Railway PSU, order announcements"),
    "IRFC":       (3.2, 1.80, "T2", "Railway capex, budget allocation"),
    "INOXWIND":   (4.2, 1.86, "T2", "Wind orders trigger 5-8% moves"),
    "IREDA":      (4.2, 2.05, "T3", "Green energy lending, retail frenzy"),
    "SUZLON":     (4.5, 2.15, "T3", "Wind orders, 5-10% days possible"),
    "COCHINSHIP": (4.0, 2.00, "T3", "Naval orders, defence export"),
    "GARDENREACH":(4.5, 2.15, "T3", "Naval shipbuilding, very reactive"),
    "HFCL":       (4.0, 2.05, "T3", "BharatNet orders, 5G theme"),
    "TITAGARH":   (4.5, 2.12, "T3", "Metro/railway wagon orders, PLI"),
    "NHPC":       (2.0, 1.35, "T2", "Hydropower PSU, green energy policy"),
    "ATHERENERG": (5.0, 2.20, "T3", "EV leader IPO, institutional accumulation"),
    "OLAELEC":    (4.5, 2.10, "T3", "EV narrative, retail driven spikes"),
    "BHEL":       (2.5, 1.65, "T2", "Power/capex PSU, defence crossover"),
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
