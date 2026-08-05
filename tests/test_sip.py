"""
Tests for SIP creation, execution, pause, resume, and cancel.
"""

import uuid
import pytest
from datetime import date, timedelta

from app.services.sip_service import (
    create_sip, pause_sip, resume_sip, cancel_sip,
    compute_next_execution_after, _compute_next_execution
)
from app.models import SIPFrequency, SIPStatus


@pytest.fixture(autouse=True)
def patch_gold_price(monkeypatch):
    import app.services.purchase_service as ps
    monkeypatch.setattr(ps, "get_current_price", lambda: 9800.0)


class TestSIPCreation:
    def test_create_daily_sip(self, db):
        sip = create_sip(db, user_id=1, amount=500.0,
                         frequency=SIPFrequency.DAILY, start_date=date.today())
        assert sip.id is not None
        assert sip.status == SIPStatus.ACTIVE
        assert sip.next_execution >= date.today()

    def test_create_monthly_sip(self, db):
        sip = create_sip(db, user_id=1, amount=1000.0,
                         frequency=SIPFrequency.MONTHLY, start_date=date.today())
        assert sip.status == SIPStatus.ACTIVE

    def test_duplicate_sip_raises(self, db):
        create_sip(db, user_id=1, amount=1000.0,
                   frequency=SIPFrequency.MONTHLY, start_date=date.today())
        with pytest.raises(ValueError, match="already exists"):
            create_sip(db, user_id=1, amount=1000.0,
                       frequency=SIPFrequency.MONTHLY, start_date=date.today())

    def test_sip_with_past_start_date(self, db):
        past_date = date.today() - timedelta(days=10)
        sip = create_sip(db, user_id=1, amount=500.0,
                         frequency=SIPFrequency.DAILY, start_date=past_date)
        # next_execution should be today or in the future
        assert sip.next_execution >= date.today()

    def test_invalid_amount_raises(self, db):
        from app.utils.validators import ValidationError
        with pytest.raises(ValidationError):
            create_sip(db, user_id=1, amount=-100.0,
                       frequency=SIPFrequency.MONTHLY, start_date=date.today())


class TestSIPActions:
    def _make_sip(self, db):
        return create_sip(db, user_id=1, amount=1500.0,
                          frequency=SIPFrequency.WEEKLY, start_date=date.today())

    def test_pause_active_sip(self, db):
        sip = self._make_sip(db)
        paused = pause_sip(db, sip_id=sip.id, user_id=1)
        assert paused.status == SIPStatus.PAUSED

    def test_pause_already_paused(self, db):
        sip = self._make_sip(db)
        pause_sip(db, sip_id=sip.id, user_id=1)
        with pytest.raises(ValueError, match="already paused"):
            pause_sip(db, sip_id=sip.id, user_id=1)

    def test_cancel_sip(self, db):
        sip = self._make_sip(db)
        cancelled = cancel_sip(db, sip_id=sip.id, user_id=1)
        assert cancelled.status == SIPStatus.CANCELLED

    def test_cancel_already_cancelled(self, db):
        sip = self._make_sip(db)
        cancel_sip(db, sip_id=sip.id, user_id=1)
        with pytest.raises(ValueError, match="already cancelled"):
            cancel_sip(db, sip_id=sip.id, user_id=1)

    def test_pause_cancelled_raises(self, db):
        sip = self._make_sip(db)
        cancel_sip(db, sip_id=sip.id, user_id=1)
        with pytest.raises(ValueError, match="Cannot pause"):
            pause_sip(db, sip_id=sip.id, user_id=1)

    def test_resume_active_raises(self, db):
        sip = self._make_sip(db)
        with pytest.raises(ValueError, match="already active"):
            resume_sip(db, sip_id=sip.id, user_id=1)

    def test_resume_paused_sip(self, db):
        sip = self._make_sip(db)
        pause_sip(db, sip_id=sip.id, user_id=1)
        resumed = resume_sip(db, sip_id=sip.id, user_id=1)
        assert resumed.status == SIPStatus.ACTIVE


class TestSIPDateEdgeCases:
    def test_monthly_sip_31st_feb(self):
        """Monthly SIP anchored on 31st should clamp to last day of Feb."""
        from datetime import date
        anchor_day = 31
        # from Jan 31 → next should be Feb 28 (or 29 in leap year)
        result = compute_next_execution_after(
            SIPFrequency.MONTHLY,
            date(2024, 1, 31),
            anchor_day,
        )
        # 2024 is a leap year → Feb 29
        assert result == date(2024, 2, 29)

    def test_monthly_sip_31st_march(self):
        anchor_day = 31
        result = compute_next_execution_after(
            SIPFrequency.MONTHLY,
            date(2024, 3, 31),
            anchor_day,
        )
        assert result == date(2024, 4, 30)  # April has 30 days

    def test_weekly_advance(self):
        d = date(2024, 1, 1)
        result = compute_next_execution_after(SIPFrequency.WEEKLY, d, 1)
        assert result == date(2024, 1, 8)

    def test_daily_advance(self):
        d = date(2024, 1, 1)
        result = compute_next_execution_after(SIPFrequency.DAILY, d, 1)
        assert result == date(2024, 1, 2)


class TestSIPEndpoints:
    def test_create_sip_endpoint(self, client):
        resp = client.post("/sip/create", json={
            "user_id": 1,
            "amount": 1000.0,
            "frequency": "MONTHLY",
            "start_date": str(date.today()),
        })
        assert resp.status_code == 201
        assert resp.json()["status"] == "ACTIVE"

    def test_pause_sip_endpoint(self, client):
        create_resp = client.post("/sip/create", json={
            "user_id": 1, "amount": 500.0,
            "frequency": "WEEKLY", "start_date": str(date.today()),
        })
        sip_id = create_resp.json()["sip_id"]
        resp = client.post("/sip/pause", json={"sip_id": sip_id, "user_id": 1})
        assert resp.status_code == 200
        assert resp.json()["status"] == "PAUSED"

    def test_cancel_sip_endpoint(self, client):
        create_resp = client.post("/sip/create", json={
            "user_id": 1, "amount": 750.0,
            "frequency": "DAILY", "start_date": str(date.today()),
        })
        sip_id = create_resp.json()["sip_id"]
        resp = client.post("/sip/cancel", json={"sip_id": sip_id, "user_id": 1})
        assert resp.status_code == 200
        assert resp.json()["status"] == "CANCELLED"
