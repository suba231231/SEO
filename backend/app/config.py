from functools import lru_cache
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SEO Intelligence Engine"
    environment: str = "development"
    log_level: str = "INFO"

    jwt_secret_key: str = "dev-insecure-secret-key-change-me-at-least-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    cookie_secure: bool = False
    cors_origins: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    rate_limit_login_per_min: int = 10

    database_url: str = "postgresql+asyncpg://seo_user:seo_password@localhost:5432/seo_db"
    redis_url: str = "redis://localhost:6379/0"

    # Crawler & SSRF settings
    test_allowlist_enabled: bool = False
    test_allowlist_hosts: List[str] = []
    crawler_max_pages: int = 200
    crawler_max_depth: int = 4
    crawler_max_response_bytes: int = 5 * 1024 * 1024
    crawler_max_redirects: int = 5
    crawler_max_sitemap_entries: int = 5000
    crawler_user_agent: str = "SEOIntelligenceBot/0.1 (+https://example.invalid/bot)"

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_secret_length(cls, value: str, info) -> str:
        env = (info.data or {}).get("environment", "development")
        if env == "production" and (
            not value or len(value) < 32 or "change-me" in value
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be at least 32 non-default characters in production"
            )
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
