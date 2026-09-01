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


def test_ollama_specialist_model_defaults_to_the_fr_1110_benchmark_winner(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.delenv("OLLAMA_SPECIALIST_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.ollama_specialist_model == "qwen3:8b-q4_K_M"


def test_ollama_specialist_model_is_overridable_via_env_var(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.setenv("OLLAMA_SPECIALIST_MODEL", "some-other-tag:latest")

    settings = Settings(_env_file=None)

    assert settings.ollama_specialist_model == "some-other-tag:latest"


def test_director_model_defaults_to_claude_sonnet_5(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.delenv("DIRECTOR_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.director_model == "claude-sonnet-5"


def test_cio_model_defaults_to_claude_sonnet_5(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.delenv("CIO_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.cio_model == "claude-sonnet-5"


def test_tradier_settings_default_to_sandbox_with_no_key(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.delenv("TRADIER_API_KEY", raising=False)
    monkeypatch.delenv("TRADIER_BASE_URL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.tradier_api_key is None
    assert settings.tradier_base_url == "https://sandbox.tradier.com/v1"


def test_tradier_api_key_is_settable_via_env_var(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setenv("CSRF_SECRET", "test-csrf-secret")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@host/db")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.setenv("TRADIER_API_KEY", "sandbox-token-123")

    settings = Settings(_env_file=None)

    assert settings.tradier_api_key == "sandbox-token-123"
