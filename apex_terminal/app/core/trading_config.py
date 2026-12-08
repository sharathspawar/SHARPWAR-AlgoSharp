"""
AlgoSharp Trading Configuration
Business logic constants — watchlist, universe, risk limits, timing rules.
Infrastructure config (DB, Redis, Kafka) stays in config.py.
"""

# ── Watchlist ──────────────────────────────────────────────────────────────
WATCHLIST = [
    # EV / High-growth (T3 — high ATR, high risk)
    "ATHERENERG",   # ATR 5.0%, Beta 2.20 — relative strength leader
    "OLAELEC",      # ATR 4.5%, Beta 2.10 — EV narrative
    # Energy PSU
    "COALINDIA",    # ATR 2.1%, Beta 1.38 — T1, PSU safe play
    "ONGC",         # ATR 2.2%, Beta 1.42 — T1, oil price linkage
    "SUZLON",       # ATR 4.5%, Beta 2.15 — T3, wind order catalyst
    "TATAPOWER",    # ATR 2.8%, Beta 1.75 — T2, renewable + EV
    # Defence
    "BEL",          # ATR 2.6%, Beta 1.70 — T1, defence order newsflow
    "HAL",          # ATR 2.5%, Beta 1.68 — T1, defence contracts
    "RVNL",         # ATR 3.5%, Beta 1.90 — T2, railway PSU
    # Metal
    "TATASTEEL",    # ATR 2.8%, Beta 1.82 — T1, LME iron ore
    # Auto
    "TATAMOTORS",   # ATR 2.9%, Beta 1.80 — T1, JLR news, monthly sales
    # Banking
    "SBIN",         # ATR 2.1%, Beta 1.45 — T1, PSU bank leader
    "FEDERALBNK",   # ATR 2.5%, Beta 1.62 — T2, private mid bank
    # IT — activate when USDINR > 95
    "WIPRO",        # ATR 1.6%, Beta 1.10 — T1
    "HCLTECH",      # ATR 1.7%, Beta 1.15 — T1
]

# ── Sector map ─────────────────────────────────────────────────────────────
# Used to apply USDINR and sector-momentum boosts in signal scoring.
SECTOR_MAP: dict[str, str] = {
    "WIPRO": "IT", "HCLTECH": "IT", "INFOSYS": "IT", "TCS": "IT",
    "BEL": "Defence", "BHEL": "Defence", "RVNL": "Defence",
    "COCHINSHIP": "Defence", "HAL": "Defence",
    "COALINDIA": "Energy", "ONGC": "Energy", "NHPC": "Energy",
    "SUZLON": "Energy", "TATAPOWER": "Energy",
    "TATASTEEL": "Metal", "SAIL": "Metal", "VEDL": "Metal", "HINDCOPPER": "Metal",
    "SBIN": "Banking", "FEDERALBNK": "Banking",
    "BANKBARODA": "Banking", "AXISBANK": "Banking",
    "TATAMOTORS": "Auto", "MARUTI": "Auto",
    "ADANIENT": "Infra", "ADANIPORTS": "Infra",
    "ATHERENERG": "EV", "OLAELEC": "EV",
}

# ── Stock universe ─────────────────────────────────────────────────────────
# ATR% and Beta are computed LIVE from 60-day daily returns vs NIFTY50.
# Only tier and catalyst are static.
STOCK_UNIVERSE: dict[str, tuple[str, str]] = {
    "SBIN":        ("T1", "RBI policy, macro news"),
    "HDFCBANK":    ("T1", "VWAP scalps, credit events"),
    "ICICIBANK":   ("T1", "Banking sector rallies"),
    "AXISBANK":    ("T1", "High beta private bank, earnings"),
    "INDUSINDBK":  ("T1", "Volatile on credit/management news"),
    "TATAMOTORS":  ("T1", "JLR news, monthly sales data"),
    "RELIANCE":    ("T1", "Jio IPO newsflow, sector moves"),
    "ADANIENT":    ("T1", "Highest Nifty ATR, airport/data centre"),
    "ADANIPORTS":  ("T1", "Group news, strong F&O"),
    "ONGC":        ("T1", "Oil price, budget/subsidy news"),
    "TATASTEEL":   ("T1", "LME iron ore/HRC, affordable high ATR"),
    "JSWSTEEL":    ("T1", "Domestic steel demand, LME moves"),
    "VEDL":        ("T1", "Multi-commodity, dividend newsflow"),
    "HINDALCO":    ("T1", "Aluminium + Novelis, global commodity"),
    "COALINDIA":   ("T1", "Coal pricing, allocation policy, PSU"),
    "BEL":         ("T1", "Defence order newsflow, budget"),
    "HAL":         ("T1", "Defence contracts, export deals"),
    "WIPRO":       ("T1", "IT earnings, US tech correlation"),
    "HCLTECH":     ("T1", "Revenue guidance, results day"),
    "ZOMATO":      ("T1", "Blinkit/growth data, high beta tech"),
    "FEDERALBNK":  ("T2", "Private bank, results days active"),
    "BANKBARODA":  ("T2", "PSU bank, chart patterns"),
    "SAIL":        ("T2", "High beta PSU metal, LME days"),
    "HINDCOPPER":  ("T2", "Copper price, defence/EV demand"),
    "ADANIPOWER":  ("T2", "Power demand, group news"),
    "TATAPOWER":   ("T2", "Renewable energy, EV charging"),
    "RECLTD":      ("T2", "Power lending, budget capex"),
    "PFC":         ("T2", "Infra lending PSU, mirrors REC"),
    "RVNL":        ("T2", "Railway PSU, order announcements"),
    "IRFC":        ("T2", "Railway capex, budget allocation"),
    "INOXWIND":    ("T2", "Wind orders trigger 5-8% moves"),
    "NHPC":        ("T2", "Hydropower PSU, green energy policy"),
    "BHEL":        ("T2", "Power/capex PSU, defence crossover"),
    "IREDA":       ("T3", "Green energy lending, retail frenzy"),
    "SUZLON":      ("T3", "Wind orders, 5-10% days possible"),
    "COCHINSHIP":  ("T3", "Naval orders, defence export"),
    "GARDENREACH": ("T3", "Naval shipbuilding, very reactive"),
    "HFCL":        ("T3", "BharatNet orders, 5G theme"),
    "TITAGARH":    ("T3", "Metro/railway wagon orders, PLI"),
    "ATHERENERG":  ("T3", "EV leader IPO, institutional accumulation"),
    "OLAELEC":     ("T3", "EV narrative, retail driven spikes"),
}

# ── Risk parameters ────────────────────────────────────────────────────────
CAPITAL             = 10_000    # Default trading capital (INR)
MAX_RISK_PER_TRADE  = 200       # Max loss per trade (INR)
MAX_DAILY_LOSS      = 500       # Bot stops if total loss hits this
MAX_TRADES_PER_DAY  = 5
RISK_REWARD_RATIO   = 1.5       # Minimum R:R before entering

# ── Beta position sizing ───────────────────────────────────────────────────
# High-beta stocks get smaller position to account for gap risk.
BETA_REDUCE_HIGH    = 2.0       # Beta >= this → 30% smaller position
BETA_REDUCE_MID     = 1.7       # Beta >= this → 15% smaller position

# ── Market timing ──────────────────────────────────────────────────────────
MARKET_OPEN         = "09:15"
TRADE_START         = "09:30"   # No trades in first 15 min (volatility trap)
ENTRY_CUTOFF        = "13:30"   # No new entries after 1:30 PM
SQUARE_OFF_TIME     = "15:10"   # Hard exit all positions
MARKET_CLOSE        = "15:30"
SCAN_INTERVAL_SEC   = 60

# ── Gap-up filter ──────────────────────────────────────────────────────────
# Lesson: stocks that gap up >1.2% often dump in first 30 min.
GAP_UP_THRESHOLD    = 0.012
GAP_UP_WAIT_MINS    = 30

# ── Exit triggers ──────────────────────────────────────────────────────────
# Lesson (COALINDIA trade): growing sell wall = exit immediately.
SELL_WALL_GROW_CHECKS = 3       # Consecutive checks showing sell wall growing
# Lesson: dead trade = free up capital.
STAGNANT_MINUTES      = 30      # Exit if no 30% progress toward target after this many minutes
STAGNANT_CHECKS       = 6       # DEPRECATED: counted ticks (exited after ~6 s live); kept for reference only

# ── Market context ─────────────────────────────────────────────────────────
# Update manually at session start. Source: NSE website / broker terminal.
VIX_LEVEL           = 18.0
VIX_HIGH_THRESHOLD  = 18.0      # Above → wider targets, elevated risk
USDINR              = 96.0
USDINR_IT_THRESHOLD = 95.0      # Above → add bonus to IT stock signals

# ── Signal threshold ───────────────────────────────────────────────────────
SIGNAL_SCORE_THRESHOLD = 60     # Minimum score (0-100) to generate a signal

# ── Data settings ──────────────────────────────────────────────────────────
HISTORICAL_DAYS   = 90          # Daily candles for S/D zone detection
INTRADAY_CANDLES  = 75          # 5-min candles (~6.25 hrs)

# ── Product / Exchange ─────────────────────────────────────────────────────
PRODUCT  = "MIS"
EXCHANGE = "NSE"
