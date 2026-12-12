"""Small reusable helper functions."""

from __future__ import annotations

import re
from datetime import datetime


def format_naira(amount: float | int | None, compact: bool = False) -> str:
    """Format a number as Naira, e.g. ``₦125,000,000`` or ``₦125.0M``."""
    if amount is None:
        return "—"
    amount = float(amount)
    if compact:
        for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
            if abs(amount) >= limit:
                return f"₦{amount / limit:,.1f}{suffix}"
    return f"₦{amount:,.0f}"


def percent(value: float | None, digits: int = 1) -> str:
    """Format a fraction (0.123) as a percentage (12.3%)."""
    return "—" if value is None else f"{value * 100:.{digits}f}%"


def timestamped_filename(prefix: str, extension: str) -> str:
    """Return a safe filename like ``properties_20261201_143000.csv``."""
    prefix = re.sub(r"[^A-Za-z0-9_-]+", "_", prefix).strip("_") or "export"
    return f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.{extension.lstrip('.')}"


def yes_no(value: object) -> str:
    """Render a boolean-like value as Yes/No."""
    return "Yes" if value in (True, 1, "1") else "No"
