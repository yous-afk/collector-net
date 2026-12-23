"""Chart scaling helpers that keep price levels inside the plot."""
from __future__ import annotations

from typing import Iterable


def padded_price_range(prices: Iterable[float], levels: Iterable[float] = (), padding: float = 0.08) -> tuple[float, float]:
    """Return bounds containing prices and levels, with proportional headroom."""
    values = [float(value) for value in (*list(prices), *list(levels))]
    if not values:
        raise ValueError("At least one price or level is required")
    if padding < 0:
        raise ValueError("padding must not be negative")
    low, high = min(values), max(values)
    margin = (high - low) * padding if high != low else max(abs(high) * padding, 1.0)
    return low - margin, high + margin


def level_question(resistance: float, support: float, formatter) -> str:
    """Wrap the video outro so both price levels fit inside a vertical frame."""
    return f"Break {formatter(resistance)}\nor retest {formatter(support)}?"
