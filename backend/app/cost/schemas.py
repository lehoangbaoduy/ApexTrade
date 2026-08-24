from decimal import Decimal

from pydantic import BaseModel


class BudgetStatusResponse(BaseModel):
    spent_usd: Decimal
    cap_usd: Decimal
    remaining_usd: Decimal
    exhausted: bool
