import pytest

from app.config import get_database_url


@pytest.fixture(autouse=True)
def clear_database_url_cache():
    get_database_url.cache_clear()
    yield
    get_database_url.cache_clear()


def test_development_defaults_to_local_sqlite(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert get_database_url() == "sqlite:///./bankready.db"


def test_production_requires_database_url(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL is required"):
        get_database_url()


def test_production_rejects_sqlite(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./bankready.db")
    with pytest.raises(RuntimeError, match="SQLite is not supported"):
        get_database_url()


def test_production_accepts_postgresql_url(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://bankready:secret@example.invalid/bankready"
    )
    assert get_database_url().startswith("postgresql+psycopg://")


def test_unknown_environment_is_rejected(monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    with pytest.raises(RuntimeError, match="APP_ENV must be"):
        get_database_url()
