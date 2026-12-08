from decimal import Decimal
from typing import Dict, List, Optional
from app.schemas.risk import RiskLimits, PortfolioRisk
from app.models.order import Order, TransactionType
from app.schemas.market import Tick
from app.core.trading_config import (
    RISK_REWARD_RATIO, BETA_REDUCE_HIGH, BETA_REDUCE_MID,
)
from app.core.dev_state import dev_state
import structlog

logger = structlog.get_logger()


def beta_adjusted_qty(capital: Decimal, entry: Decimal, stop_loss: Decimal,
                       live_beta: float, max_risk: Decimal) -> int:
    """
    Position size with live-beta reduction.
    High-beta stocks get smaller position to account for gap risk.
    """
    risk_per_share = abs(float(entry) - float(stop_loss))
    if risk_per_share == 0:
        return 0

    if live_beta >= BETA_REDUCE_HIGH:
        effective_risk = float(max_risk) * 0.70   # 30% smaller
    elif live_beta >= BETA_REDUCE_MID:
        effective_risk = float(max_risk) * 0.85   # 15% smaller
    else:
        effective_risk = float(max_risk)

    qty     = int(effective_risk / risk_per_share)
    max_qty = int(float(capital) / float(entry))
    return max(0, min(qty, max_qty))


def validate_rr(entry: float, target: float, stop_loss: float,
                min_rr: float = RISK_REWARD_RATIO) -> tuple[bool, str]:
    """Validate that R:R ratio meets minimum threshold."""
    risk   = abs(entry - stop_loss)
    reward = abs(target - entry)
    if risk == 0:
        return False, "Zero risk — invalid SL"
    rr = reward / risk
    if rr < min_rr:
        return False, f"R:R {round(rr, 2)} below minimum {min_rr}"
    return True, f"R:R {round(rr, 2)} OK"


class RiskManager:
    def __init__(self, limits: RiskLimits):
        self.limits        = limits
        self.current_risk  = PortfolioRisk()
        self.positions:    Dict[str, Decimal] = {}   # symbol → net qty
        self.last_prices:  Dict[str, Decimal] = {}
        self.entry_prices: Dict[str, Decimal] = {}

        # Consecutive loss tracking (lesson: 2 losses in a row → stop trading)
        self.consecutive_losses: int = 0
        self.MAX_CONSECUTIVE_LOSSES = 2

    # ── Position updates ──────────────────────────────────────────────────

    def update_position(self, symbol: str, quantity: Decimal, price: Decimal) -> None:
        """Call on every order fill."""
        if symbol not in self.positions:
            self.positions[symbol]    = Decimal("0")
            self.entry_prices[symbol] = price

        self.positions[symbol]   += quantity
        self.last_prices[symbol]  = price

        if self.positions[symbol] == 0:
            self.positions.pop(symbol)
            self.entry_prices.pop(symbol)

        self._recalculate()

    def update_market_price(self, tick: Tick) -> None:
        """Update MTM P&L on every tick."""
        if tick.symbol in self.positions:
            self.last_prices[tick.symbol] = tick.ltp
            self._recalculate()

    def record_trade_result(self, pnl: float) -> None:
        """Track win/loss streak for consecutive-loss kill switch."""
        if pnl < 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0

    # ── Order validation ──────────────────────────────────────────────────

    def reduces_position(self, order: Order) -> bool:
        """True if the order only shrinks an existing position (an exit, never a flip)."""
        held = self.positions.get(order.symbol, Decimal("0"))
        if held == 0 or order.transaction_type is None:
            return False
        qty = Decimal(str(order.quantity))
        signed = qty if order.transaction_type == TransactionType.BUY else -qty
        return (signed > 0) != (held > 0) and abs(signed) <= abs(held)

    def validate_order(self, order: Order) -> tuple[bool, Optional[str]]:
        """
        Gate every order through risk limits.

        Orders that only reduce an existing position are always allowed: a limit
        breach must never trap the account in the position that caused it.
        """
        if self.reduces_position(order):
            return True, None

        if dev_state.trading_halted:
            return False, f"TRADING_HALTED — {dev_state.halt_reason or 'kill switch'}; only exits allowed"

        if order.symbol in self.limits.instruments_blacklist:
            return False, "INSTRUMENT_BLACKLISTED"

        if self.current_risk.risk_level == "RED":
            return False, "KILL_SWITCH_ACTIVE — multiple risk limits breached; only exits allowed"

        if self.current_risk.risk_level == "ORANGE":
            return False, "DAILY_LOSS_LIMIT — daily loss limit breached; only exits allowed"

        if self.consecutive_losses >= self.MAX_CONSECUTIVE_LOSSES:
            return False, f"CONSECUTIVE_LOSS_LIMIT — {self.consecutive_losses} losses in a row"

        order_value = order.quantity * (
            order.price or self.last_prices.get(order.symbol, Decimal("0"))
        )
        if order_value > self.limits.max_position_size:
            return False, "MAX_POSITION_SIZE_EXCEEDED"

        return True, None

    # ── Internal ──────────────────────────────────────────────────────────

    def _recalculate(self) -> None:
        net_pnl          = Decimal("0")
        total_exposure   = Decimal("0")
        concentration: Dict[str, float] = {}

        for symbol, qty in self.positions.items():
            ltp   = self.last_prices.get(symbol, Decimal("0"))
            entry = self.entry_prices.get(symbol, ltp)
            net_pnl        += (ltp - entry) * qty
            total_exposure += abs(qty * ltp)

        self.current_risk.net_pnl              = net_pnl
        self.current_risk.total_exposure       = total_exposure
        self.current_risk.open_positions_count = len(self.positions)

        if total_exposure > 0:
            for symbol, qty in self.positions.items():
                ltp = self.last_prices.get(symbol, Decimal("0"))
                concentration[symbol] = float(abs(qty * ltp) / total_exposure * 100)

        self.current_risk.concentration_risk_pct = concentration
        self._check_limits()

    def _check_limits(self) -> None:
        breaches: List[str] = []

        if self.current_risk.net_pnl <= -self.limits.max_portfolio_loss_per_day:
            breaches.append("MAX_DAILY_LOSS_BREACHED")

        if self.current_risk.open_positions_count > self.limits.max_open_positions:
            breaches.append("MAX_OPEN_POSITIONS_EXCEEDED")

        if self.current_risk.total_exposure > 0:
            leverage = float(self.current_risk.total_exposure / Decimal(str(float(self.limits.max_position_size) * self.limits.max_open_positions or 1)))
            if leverage > self.limits.max_leverage:
                breaches.append("MAX_LEVERAGE_EXCEEDED")

        self.current_risk.breached_limits = breaches
        self.current_risk.risk_level = (
            "RED"    if len(breaches) >= 2 else
            "ORANGE" if len(breaches) == 1 and "MAX_DAILY_LOSS" in breaches[0] else
            "YELLOW" if len(breaches) == 1 else
            "GREEN"
        )

        if self.current_risk.risk_level in ("ORANGE", "RED"):
            logger.error("RISK LIMIT BREACHED",
                         level=self.current_risk.risk_level,
                         breaches=breaches)
