"""Watchlist REST request/response shapes. Spec: APEXTR-INFRA-013."""
from datetime import datetime

from pydantic import BaseModel, Field

# Equity ticker shape only — matches app/pipeline/schemas.py's SYMBOL_PATTERN
# and app/market/router.py's SYMBOL_PATH_PATTERN, validated at this boundary
# before the symbol ever reaches resolve_and_check_symbol / an outbound
# Alpaca URL.
SYMBOL_PATTERN = r"^[A-Za-z]{1,6}(\.[A-Za-z]{1,2})?$"


class AddWatchlistItemRequest(BaseModel):
    symbol: str = Field(pattern=SYMBOL_PATTERN, min_length=1, max_length=10)


class UpdateMonitoringRequest(BaseModel):
    enabled: bool


class WatchlistItemResponse(BaseModel):
    symbol: str
    continuous_monitoring_enabled: bool
    created_at: datetime


class WatchlistResponse(BaseModel):
    items: list[WatchlistItemResponse]
