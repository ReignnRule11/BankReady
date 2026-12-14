import os
from functools import lru_cache


@lru_cache
def get_database_url() -> str:
    """Return the configured SQLAlchemy URL.

    SQLite is the local-development default. Deployments must set DATABASE_URL
    to a managed PostgreSQL connection string.
    """
    return os.getenv("DATABASE_URL", "sqlite:///./bankready.db")


def get_supabase_url() -> str:
    """Return the Supabase project URL or fail closed when it is not configured."""
    value = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    if not value:
        raise RuntimeError("SUPABASE_URL is required for authenticated API operations")
    return value


def get_supabase_issuer() -> str:
    return f"{get_supabase_url()}/auth/v1"


def get_supabase_jwks_url() -> str:
    return f"{get_supabase_issuer()}/.well-known/jwks.json"


def get_supabase_audience() -> str:
    return os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated").strip() or "authenticated"
