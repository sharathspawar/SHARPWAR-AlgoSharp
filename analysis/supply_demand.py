import pandas as pd
import numpy as np


def find_zones(df, lookback=5, min_touches=2, zone_tolerance=0.003):
    """
    Identify supply and demand zones from daily candles.
    A zone is a price level where price reversed significantly multiple times.
    """
    highs = df["high"].values
    lows = df["low"].values
    closes = df["close"].values
    n = len(df)

    demand_zones = []  # (zone_low, zone_high) — price bounced UP from here
    supply_zones = []  # (zone_low, zone_high) — price bounced DOWN from here

    for i in range(lookback, n - lookback):
        # Demand zone: local low — price dropped then reversed up strongly
        is_local_low = lows[i] == min(lows[i - lookback:i + lookback + 1])
        if is_local_low:
            zone_low = lows[i]
            zone_high = closes[i]
            demand_zones.append({
                "type": "demand",
                "low": round(zone_low, 2),
                "high": round(zone_high, 2),
                "mid": round((zone_low + zone_high) / 2, 2),
                "date": df.index[i],
                "strength": _count_touches(df, zone_low, zone_high, zone_tolerance)
            })

        # Supply zone: local high — price rose then reversed down strongly
        is_local_high = highs[i] == max(highs[i - lookback:i + lookback + 1])
        if is_local_high:
            zone_low = closes[i]
            zone_high = highs[i]
            supply_zones.append({
                "type": "supply",
                "low": round(zone_low, 2),
                "high": round(zone_high, 2),
                "mid": round((zone_low + zone_high) / 2, 2),
                "date": df.index[i],
                "strength": _count_touches(df, zone_low, zone_high, zone_tolerance)
            })

    # Filter: keep only zones touched multiple times
    demand_zones = [z for z in demand_zones if z["strength"] >= min_touches]
    supply_zones = [z for z in supply_zones if z["strength"] >= min_touches]

    # Keep most recent 3 of each
    demand_zones = sorted(demand_zones, key=lambda x: x["date"], reverse=True)[:3]
    supply_zones = sorted(supply_zones, key=lambda x: x["date"], reverse=True)[:3]

    return demand_zones, supply_zones


def _count_touches(df, zone_low, zone_high, tolerance):
    """Count how many times price entered this zone."""
    buffer = (zone_high - zone_low) * tolerance
    touches = (
        (df["low"] <= zone_high + buffer) &
        (df["high"] >= zone_low - buffer)
    ).sum()
    return int(touches)


def get_nearest_zone(current_price, demand_zones, supply_zones):
    """Return the nearest demand zone below and supply zone above current price."""
    nearest_demand = None
    nearest_supply = None

    demands_below = [z for z in demand_zones if z["high"] < current_price]
    if demands_below:
        nearest_demand = max(demands_below, key=lambda x: x["high"])

    supplies_above = [z for z in supply_zones if z["low"] > current_price]
    if supplies_above:
        nearest_supply = min(supplies_above, key=lambda x: x["low"])

    return nearest_demand, nearest_supply
