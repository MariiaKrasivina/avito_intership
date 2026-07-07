from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.features.users.schemas import GetReviewResponse, UserResponse
from app.features.users.service import get_user_reviews, set_user_active

router = APIRouter(prefix="/users", tags=["Users"])


class ActivePayload(BaseModel):
    is_active: bool


@router.patch("/{user_id}/active", response_model=UserResponse)
async def set_activity(
    user_id: str, payload: ActivePayload, session: AsyncSession = Depends(get_db)
):
    return await set_user_active(session, user_id, payload.is_active)


@router.get("/{user_id}/reviews", response_model=GetReviewResponse)
async def get_review(user_id: str, session: AsyncSession = Depends(get_db)):
    return await get_user_reviews(session, user_id)
