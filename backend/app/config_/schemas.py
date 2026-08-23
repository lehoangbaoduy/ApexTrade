from pydantic import BaseModel, ConfigDict, Field

# PRD §17.1 recommended defaults — prototype defaults for paper-trading
# validation, remain configurable within the bounds below.
DEFAULT_RISK_POLICY = {
    "max_position_pct_nav": 0.10,
    "max_loss_pct_nav_per_trade": 0.01,
    "max_sector_pct_nav": 0.25,
    "max_simultaneous_names": 12,
    "daily_loss_halt_pct_nav": 0.02,
    "var_ceiling_pct_nav": 0.025,
    "dis_floor": 45,
    "gross_delta_exposure_ceiling_pct_nav": 1.0,
    "gamma_stress_ceiling_pct_nav": 0.005,
}

# PRD §15.1/§15.3: lightweight 1-15m default 5m, full committee 15-120m default 30m.
DEFAULT_SCHEDULER_POLICY = {
    "lightweight_monitor_interval_minutes": 5,
    "full_committee_eligibility_interval_minutes": 30,
}

# PRD D61: $10.00/month hard maximum by default.
DEFAULT_BUDGET_POLICY = {"anthropic_monthly_budget_usd_cap": 10.00}


class OrganizationConfigResponse(BaseModel):
    risk_policy: dict
    scheduler_policy: dict
    budget_policy: dict
    paper_trading_only: bool
    risk_approval_required: bool
    revision: int


class OrganizationConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_position_pct_nav: float | None = Field(default=None, gt=0, le=1)
    max_loss_pct_nav_per_trade: float | None = Field(default=None, gt=0, le=1)
    max_sector_pct_nav: float | None = Field(default=None, gt=0, le=1)
    max_simultaneous_names: int | None = Field(default=None, gt=0)
    daily_loss_halt_pct_nav: float | None = Field(default=None, gt=0, le=1)
    var_ceiling_pct_nav: float | None = Field(default=None, gt=0, le=1)
    dis_floor: float | None = Field(default=None, ge=0, le=100)
    gross_delta_exposure_ceiling_pct_nav: float | None = Field(default=None, gt=0)
    gamma_stress_ceiling_pct_nav: float | None = Field(default=None, gt=0, le=1)

    scheduler_lightweight_monitor_interval_minutes: int | None = Field(default=None, ge=1, le=15)
    scheduler_full_committee_eligibility_interval_minutes: int | None = Field(default=None, ge=15, le=120)

    anthropic_monthly_budget_usd_cap: float | None = Field(default=None, gt=0, le=10.00)


class UserPreferencesResponse(BaseModel):
    focus_symbol: str | None
    theme: str


class UserPreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    focus_symbol: str | None = Field(default=None, max_length=10)
    theme: str | None = Field(default=None, max_length=20)
