# backend/app/config.py
from __future__ import annotations
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./duedash.db"
    gemini_api_key: str = ""
    gemini_token_budget_monthly: int = 1_000_000
    prava_secret_key: str = ""
    prava_publishable_key: str = ""
    prava_base_url: str = "https://sandbox.api.prava.space"
    spend_limit: float = 100.0
    poll_interval_seconds: int = 120
    frontend_origin: str = "http://localhost:5173"

    class Config:
        env_file = ".env"


settings = Settings()
