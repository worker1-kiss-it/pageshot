from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    app_name: str = "PageShot"
    secret_key: str = "change-me-in-production"
    database_url: str = "sqlite:///./pageshot.db"
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_starter_price_id: str = ""
    stripe_pro_price_id: str = ""
    base_url: str = "http://localhost:8000"
    rate_limit_per_minute: int = 30

    # Plan limits
    free_limit: int = 50
    starter_limit: int = 500
    pro_limit: int = 5000

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
