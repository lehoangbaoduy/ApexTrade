from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.cost.schemas import BudgetStatusResponse
from app.cost.service import get_budget_status
from app.db.base import get_session

router = APIRouter()


@router.get("/api/budget/status", response_model=BudgetStatusResponse)
async def get_budget_status_route(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)
) -> BudgetStatusResponse:
    status = await get_budget_status(session)
    return BudgetStatusResponse(
        spent_usd=status.spent_usd,
        cap_usd=status.cap_usd,
        remaining_usd=status.remaining_usd,
        exhausted=status.exhausted,
    )
