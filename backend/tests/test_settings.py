import pytest
from pydantic import ValidationError

from app.core.settings import Settings


def test_settings_requires_secrets_no_insecure_default(monkeypatch):
    for var in ("JWT_SECRET", "CSRF_SECRET", "DATABASE_URL", "REDIS_URL"):
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")

    settings = Settings(_env_file=None)

    assert settings.jwt_secret == "test-jwt-secret"
    assert settings.csrf_secret == "test-csrf-secret"
