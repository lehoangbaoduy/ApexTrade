from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration loaded from environment variables (.env in local dev).

    No secret ever has a hard-coded default here — an unset provider key
    means that provider's adapter reports UNAVAILABLE, not a fabricated value.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="forbid")

    database_url: str
    redis_url: str

    jwt_secret: str
    csrf_secret: str

    alpaca_api_key_id: str | None = None
    alpaca_api_secret_key: str | None = None
    fred_api_key: str | None = None
    alpha_vantage_api_key: str | None = None
    anthropic_api_key: str | None = None
    resend_api_key: str | None = None

    ollama_base_url: str = "http://ollama:11434"

    dev_mode: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
