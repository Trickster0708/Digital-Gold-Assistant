"""
FastAPI application entry point.

Startup sequence:
1. Create DB tables
2. Seed a default test user (id=1) if not present
3. Start the APScheduler background scheduler
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import create_tables, SessionLocal
from app.models import User
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.gold_price_service import get_current_price
from app.schemas import HealthResponse
from app.services.logger import log_info

from app.routers import chat, purchase, sip, ledger, user


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup ---
    create_tables()
    _seed_default_user()
    start_scheduler()
    log_info("app_started", app=settings.app_name)
    yield
    # --- shutdown ---
    stop_scheduler()
    log_info("app_stopped")


def _seed_default_user() -> None:
    """Create user id=1 if it doesn't exist, so examples work out of the box."""
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.id == 1).first():
            db.add(User(id=1, name="Default User"))
            db.commit()
            log_info("seeded_default_user", user_id=1)
    finally:
        db.close()


app = FastAPI(
    title=settings.app_name,
    description="AI-powered digital gold investment assistant",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(user.router)
app.include_router(chat.router)
app.include_router(purchase.router)
app.include_router(sip.router)
app.include_router(ledger.router)


@app.get("/", include_in_schema=False)
def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health():
    return HealthResponse(status="ok", gold_price=get_current_price())

