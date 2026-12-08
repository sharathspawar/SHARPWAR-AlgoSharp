from typing import Dict, List, Any, Optional

class DevState:
    def __init__(self):
        self.prices: Dict[str, float] = {}
        self.positions: List[Dict] = []
        self.orders: List[Dict] = []
        self.equity: float = 9986.30
        self.daily_pnl: float = 0.0
        self.trade_events: List[Dict] = []
        self.holdings: List[Dict] = []

        # Active monitored trades: symbol -> trade metadata
        # Each entry: {trade_id, symbol, qty, entry, sl, target, side, order_tag, triggered}
        self.monitored_trades: Dict[str, Dict] = {}

        # Kite access token (injected at runtime via /kite/token endpoint)
        self.kite_access_token: Optional[str] = None
        self.kite_api_key: Optional[str] = None

        # Set by the kill switch; new orders and new monitored trades are refused until resumed.
        self.trading_halted: bool = False
        self.halt_reason: Optional[str] = None
        self.last_kill_report: Optional[Dict] = None

        # Angel SmartAPI — data feed credentials
        self.angel_authenticated: bool = False
        self.angel_client_code: Optional[str] = None

dev_state = DevState()
