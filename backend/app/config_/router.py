from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.config_.schemas import (
    OrganizationConfigResponse,
    OrganizationConfigUpdate,
    UserPreferencesResponse,
    UserPreferencesUpdate,
)
from app.config_.service import (
    get_or_create_org_config,
    get_or_create_user_preferences,
    update_org_config,
    update_user_preferences,
)
from app.db.base import get_session

router = APIRouter()


@router.get("/api/config", response_model=OrganizationConfigResponse)
async def get_config(user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    return await get_or_create_org_config(session)


@router.put("/api/config", response_model=OrganizationConfigResponse)
async def put_config(
    body: OrganizationConfigUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await update_org_config(session, changed_by_user_id=user.id, update=body)


@router.get("/api/me/preferences", response_model=UserPreferencesResponse)
async def get_preferences(user: User = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    return await get_or_create_user_preferences(session, user_id=user.id)


@router.put("/api/me/preferences", response_model=UserPreferencesResponse)
async def put_preferences(
    body: UserPreferencesUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    return await update_user_preferences(session, user_id=user.id, update=body)
