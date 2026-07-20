# backend/app/config.py
from __future__ import annotations
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./duedash.db"
    gemini_api_key: str = ""
    gemini_api_keys: str = ""
    gemini_token_budget_monthly: int = 1_000_000
    prava_secret_key: str = ""
    prava_publishable_key: str = ""
    prava_base_url: str = "https://sandbox.api.prava.space"
    gmail_mbox_path: str = "sample_data/gmail_takeout.mbox"
    spend_limit: float = 100.0
    poll_interval_seconds: int = 120
    frontend_origin: str = "http://localhost:5173"

    class Config:
        env_file = ".env"

    def gemini_key_list(self) -> list[str]:
        keys = [k.strip() for k in self.gemini_api_keys.split(",") if k.strip()]
        if keys:
            return keys
        return [self.gemini_api_key] if self.gemini_api_key else []


settings = Settings()
