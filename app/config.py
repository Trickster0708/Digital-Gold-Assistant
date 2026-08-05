"""
Application configuration loaded from environment variables.
All settings have sensible defaults so the app runs without a .env file.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # --- Database ---
    database_url: str = "sqlite:///./gold.db"

    # --- Gemini ---
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"

    # --- Gold Price ---
    default_gold_price: float = 9800.0  # ₹ per gram
    gold_price_api_url: str = ""        # optional external feed

    # --- Purchase Limits ---
    min_purchase_amount: float = 10.0        # ₹
    max_purchase_amount: float = 10_000_000.0  # ₹ 1 crore safety cap

    # --- App ---
    app_name: str = "Digital Gold AI Assistant"
    debug: bool = False

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
