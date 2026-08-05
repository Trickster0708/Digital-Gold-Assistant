"""
Tests for the purchase service (unit) and /buy endpoint (integration).

All tests run against an in-memory SQLite database.
Gold price is monkeypatched to a fixed ₹9800/gram so calculations are deterministic.
"""

import uuid
import pytest
from decimal import Decimal

from app.services.purchase_service import execute_purchase, _round_gold, _round_amount
from app.utils.validators import ValidationError


FIXED_PRICE = 9800.0  # ₹/gram


@pytest.fixture(autouse=True)
def patch_gold_price(monkeypatch):
    """Pin the gold price for all purchase tests."""
    import app.services.purchase_service as ps
    monkeypatch.setattr(ps, "get_current_price", lambda: FIXED_PRICE)


# ---------------------------------------------------------------------------
# Rounding helpers (unit tests – these MUST stay exactly correct)
# ---------------------------------------------------------------------------

class TestRounding:
    def test_round_amount_two_dp(self):
        assert _round_amount(333.335) == 333.34
        assert _round_amount(333.334) == 333.33

    def test_round_gold_four_dp(self):
        # 5000 / 9800 = 0.510204...  → 0.5102
        result = _round_gold(5000 / FIXED_PRICE)
        assert result == pytest.approx(0.5102, abs=1e-9)

    def test_round_gold_333_33(self):
        # 333.33 / 9800 = 0.034013...  → 0.0340
        result = _round_gold(333.33 / FIXED_PRICE)
        assert result == pytest.approx(0.0340, abs=1e-9)


# ---------------------------------------------------------------------------
# Purchase service (unit)
# ---------------------------------------------------------------------------

class TestPurchaseService:
    def test_purchase_success(self, db):
        req_id = str(uuid.uuid4())
        purchase, is_dup = execute_purchase(db, user_id=1, amount_rupees=5000.0, request_id=req_id)
        assert purchase.id is not None
        assert is_dup is False
        assert purchase.gold_quantity == pytest.approx(0.5102, abs=1e-9)
        assert purchase.amount_rupees == pytest.approx(5000.0, abs=0.01)
        assert purchase.gold_price == FIXED_PRICE

    def test_duplicate_purchase_blocked(self, db):
        req_id = str(uuid.uuid4())
        p1, _ = execute_purchase(db, user_id=1, amount_rupees=1000.0, request_id=req_id)
        p2, is_dup = execute_purchase(db, user_id=1, amount_rupees=1000.0, request_id=req_id)
        assert is_dup is True
        assert p1.id == p2.id  # same record returned

    def test_negative_amount_raises(self, db):
        with pytest.raises(ValidationError, match="greater than zero"):
            execute_purchase(db, user_id=1, amount_rupees=-500.0, request_id=str(uuid.uuid4()))

    def test_zero_amount_raises(self, db):
        with pytest.raises(ValidationError, match="greater than zero"):
            execute_purchase(db, user_id=1, amount_rupees=0.0, request_id=str(uuid.uuid4()))

    def test_too_small_amount_raises(self, db):
        with pytest.raises(ValidationError, match="Minimum"):
            execute_purchase(db, user_id=1, amount_rupees=0.5, request_id=str(uuid.uuid4()))

    def test_extremely_large_amount_raises(self, db):
        with pytest.raises(ValidationError, match="exceeds"):
            execute_purchase(db, user_id=1, amount_rupees=999_999_999.0, request_id=str(uuid.uuid4()))

    def test_333_33_rounding_correct(self, db):
        purchase, _ = execute_purchase(db, user_id=1, amount_rupees=333.33, request_id=str(uuid.uuid4()))
        # 333.33 / 9800 = 0.03401326...  rounded to 4dp = 0.0340
        assert purchase.gold_quantity == pytest.approx(0.0340, abs=1e-9)
        assert purchase.amount_rupees == pytest.approx(333.33, abs=0.01)

    def test_unique_request_ids_create_separate_purchases(self, db):
        p1, _ = execute_purchase(db, user_id=1, amount_rupees=1000.0, request_id=str(uuid.uuid4()))
        p2, _ = execute_purchase(db, user_id=1, amount_rupees=1000.0, request_id=str(uuid.uuid4()))
        assert p1.id != p2.id


# ---------------------------------------------------------------------------
# /buy endpoint (integration)
# ---------------------------------------------------------------------------

class TestBuyEndpoint:
    def test_buy_endpoint_success(self, client):
        resp = client.post("/buy", json={
            "user_id": 1,
            "amount_rupees": 5000.0,
            "request_id": str(uuid.uuid4()),
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["gold_quantity"] == pytest.approx(0.5102, abs=1e-9)

    def test_buy_endpoint_negative(self, client):
        resp = client.post("/buy", json={
            "user_id": 1,
            "amount_rupees": -100.0,
            "request_id": str(uuid.uuid4()),
        })
        assert resp.status_code == 422

    def test_buy_endpoint_duplicate(self, client):
        req_id = str(uuid.uuid4())
        client.post("/buy", json={"user_id": 1, "amount_rupees": 500.0, "request_id": req_id})
        resp = client.post("/buy", json={"user_id": 1, "amount_rupees": 500.0, "request_id": req_id})
        # Duplicate returns 200 with detail
        assert resp.status_code == 200 or resp.status_code == 409

    def test_buy_user_not_found(self, client):
        resp = client.post("/buy", json={
            "user_id": 9999,
            "amount_rupees": 1000.0,
            "request_id": str(uuid.uuid4()),
        })
        assert resp.status_code == 404
