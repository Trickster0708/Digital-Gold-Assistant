"""
Tests for the gold price service, especially the failure/fallback path.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

import app.services.gold_price_service as gps


class TestGoldPriceService:
    def test_default_price(self):
        price = gps.get_current_price()
        assert price == 9800.0  # default from settings

    @pytest.mark.asyncio
    async def test_refresh_no_api_url(self, monkeypatch):
        monkeypatch.setattr(gps.settings, "gold_price_api_url", "")
        price = await gps.refresh_gold_price()
        assert price == gps._cached_price  # unchanged

    @pytest.mark.asyncio
    async def test_refresh_api_success(self, monkeypatch):
        monkeypatch.setattr(gps.settings, "gold_price_api_url", "https://fake.api/gold")
        gps._cached_price = 9800.0

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {"price": 10200.0}

        with patch("app.services.gold_price_service.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(return_value=MagicMock(
                get=AsyncMock(return_value=mock_response)
            ))
            mock_client.return_value.__aexit__ = AsyncMock(return_value=False)
            price = await gps.refresh_gold_price()

        assert price == 10200.0
        assert gps._cached_price == 10200.0

        # Reset
        gps._cached_price = 9800.0

    @pytest.mark.asyncio
    async def test_refresh_api_failure_uses_cache(self, monkeypatch):
        """On API failure, cached price is returned and no exception is raised."""
        monkeypatch.setattr(gps.settings, "gold_price_api_url", "https://fake.api/gold")
        gps._cached_price = 9800.0

        with patch("app.services.gold_price_service.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__ = AsyncMock(side_effect=Exception("Network error"))
            mock_client.return_value.__aexit__ = AsyncMock(return_value=False)
            price = await gps.refresh_gold_price()

        # Must not crash, must return cached value
        assert price == 9800.0

    def test_price_zero_positive(self):
        """Gold price must always be positive."""
        assert gps.get_current_price() > 0
