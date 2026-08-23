from datetime import datetime

from pydantic import BaseModel


class ProviderHealthResponse(BaseModel):
    provider_name: str
    status: str
    consecutive_successes: int
    last_checked_at: datetime | None
    last_error: str | None


class ProviderHealthListResponse(BaseModel):
    providers: list[ProviderHealthResponse]
