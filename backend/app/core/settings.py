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

    # SEC's fair-access policy requires a real contact identifier in every
    # request's User-Agent, not a generic default — unset means Unavailable.
    sec_edgar_user_agent: str | None = None

    # Paper-trading only (locked project decision): the Alpaca *trading* API
    # (asset lookup) and *market data* API are different services with
    # different base URLs, even though they share the same auth headers.
    alpaca_trading_base_url: str = "https://paper-api.alpaca.markets"
    alpaca_market_data_base_url: str = "https://data.alpaca.markets"
    fred_base_url: str = "https://api.stlouisfed.org/fred"
    sec_edgar_base_url: str = "https://data.sec.gov"
    alpha_vantage_base_url: str = "https://www.alphavantage.co"
    # flow specialist stays PAUSED (specialists/registry.py) pending
    # confirmation of Tradier account-fee terms — sandbox-only, never
    # production, per locked decision (docs/IMPLEMENTATION_PLAN.md).
    tradier_api_key: str | None = None
    tradier_base_url: str = "https://sandbox.tradier.com/v1"

    ollama_base_url: str = "http://ollama:11434"
    # FR-1110 benchmark winner (docs/IMPLEMENTATION_PLAN.md M1 log): pinned by
    # tag, never "latest" (PRD §11.4) — a re-pull of the same tag stays fixed.
    ollama_specialist_model: str = "qwen3:8b-q4_K_M"

    # PRD §11.3: Directors/CIO/War Room = claude-sonnet-5. Pinned, never
    # "latest" (§11.4), same posture as ollama_specialist_model above.
    director_model: str = "claude-sonnet-5"

    # PRD §11.3: "Formal CIO recommendation" is its own model-assignment row,
    # separate from Directors — kept as its own setting rather than reused
    # from director_model even though the pinned value is identical today.
    cio_model: str = "claude-sonnet-5"

    dev_mode: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
