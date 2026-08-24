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


class AssetLookupResponse(BaseModel):
    symbol: str
    eligible: bool
    reason: str
    asset_class: str | None
    tradable: bool | None
    source: str


class BarsLookupResponse(BaseModel):
    symbol: str
    eligible: bool
    reason: str
    source: str
    bars: list[dict] | None
