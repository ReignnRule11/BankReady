from functools import lru_cache
import os


@lru_cache
def get_database_url() -> str:
    """Return the configured SQLAlchemy URL.

    SQLite is the local-development default. Deployments must set DATABASE_URL
    to a managed PostgreSQL connection string.
    """
    return os.getenv("DATABASE_URL", "sqlite:///./bankready.db")
