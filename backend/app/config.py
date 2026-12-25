import os
from functools import lru_cache


@lru_cache
def get_database_url() -> str:
    """Return the configured SQLAlchemy URL with production-safe defaults."""
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env not in {"development", "test", "production"}:
        raise RuntimeError("APP_ENV must be development, test, or production")

    configured_url = os.getenv("DATABASE_URL")
    if app_env == "production":
        if not configured_url:
            raise RuntimeError("DATABASE_URL is required in production")
        if configured_url.lower().startswith("sqlite"):
            raise RuntimeError("SQLite is not supported for production deployments")
        return configured_url

    return configured_url or "sqlite:///./bankready.db"
