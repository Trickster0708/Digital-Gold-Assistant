"""
Gold price service.

Defaults to ₹9800/gram.  If an external API URL is configured,
it will be fetched on startup and periodically refreshed by the scheduler.
On any failure the last cached price is returned and a warning is logged.
"""

import httpx

from app.config import settings
from app.services.logger import log_info, log_warning

# Module-level cache – shared across all requests
_cached_price: float = settings.default_gold_price


def get_current_price() -> float:
    """Return the current gold price in ₹ per gram."""
    return _cached_price


async def refresh_gold_price() -> float:
    """
    Attempt to fetch a fresh price from the configured external API.
    Falls back to the cached price on any error without raising.
    """
    global _cached_price

    if not settings.gold_price_api_url:
        # No external API configured – keep the default / last price
        return _cached_price

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(settings.gold_price_api_url)
            response.raise_for_status()
            data = response.json()

            # Expected shape: {"price": 9850.0}
            price = float(data["price"])
            if price <= 0:
                raise ValueError(f"Received non-positive price: {price}")

            _cached_price = price
            log_info("gold_price_refreshed", price=price)
            return _cached_price

    except Exception as exc:
        log_warning(
            "gold_price_refresh_failed",
            error=str(exc),
            fallback_price=_cached_price,
        )
        return _cached_price
