"""
APScheduler-based scheduler.

Runs two periodic jobs:
1. sip_execution_job  – every midnight, execute all due SIPs
2. gold_price_job     – every hour, refresh the cached gold price
"""

import asyncio
import uuid
from datetime import date

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import SIP, SIPStatus, Ledger, TransactionType
from app.services.gold_price_service import refresh_gold_price
from app.services.purchase_service import execute_purchase
from app.services.sip_service import compute_next_execution_after
from app.services.logger import log_info, log_error

scheduler = BackgroundScheduler(timezone="Asia/Kolkata")


def _run_sip_execution() -> None:
    """Execute all SIPs whose next_execution date is today or earlier."""
    db: Session = SessionLocal()
    today = date.today()

    try:
        due_sips = (
            db.query(SIP)
            .filter(SIP.status == SIPStatus.ACTIVE, SIP.next_execution <= today)
            .all()
        )

        for sip in due_sips:
            try:
                request_id = f"sip-{sip.id}-{sip.next_execution.isoformat()}"
                purchase, was_duplicate = execute_purchase(
                    db=db,
                    user_id=sip.user_id,
                    amount_rupees=sip.amount,
                    request_id=request_id,
                )

                if not was_duplicate:
                    # Update the ledger entry to reference this SIP
                    ledger = (
                        db.query(Ledger)
                        .filter(Ledger.purchase_id == purchase.id)
                        .first()
                    )
                    if ledger:
                        ledger.sip_id = sip.id
                        ledger.transaction_type = TransactionType.SIP_EXECUTION

                # Advance next_execution regardless (even if duplicate, we should advance)
                sip.next_execution = compute_next_execution_after(
                    sip.frequency, sip.next_execution, sip.start_date.day
                )
                db.commit()

                log_info(
                    "sip_executed",
                    sip_id=sip.id,
                    user_id=sip.user_id,
                    purchase_id=purchase.id,
                    next_execution=str(sip.next_execution),
                )

            except Exception as exc:
                db.rollback()
                log_error("sip_execution_error", sip_id=sip.id, error=str(exc))

    finally:
        db.close()


def _run_gold_price_refresh() -> None:
    """Sync wrapper to call the async refresh function."""
    asyncio.run(refresh_gold_price())


def start_scheduler() -> None:
    """Register jobs and start the scheduler (called once on app startup)."""
    scheduler.add_job(
        _run_sip_execution,
        trigger="cron",
        hour=0,
        minute=0,
        id="sip_execution",
        replace_existing=True,
    )
    scheduler.add_job(
        _run_gold_price_refresh,
        trigger="interval",
        hours=1,
        id="gold_price_refresh",
        replace_existing=True,
    )
    scheduler.start()
    log_info("scheduler_started")


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        log_info("scheduler_stopped")
