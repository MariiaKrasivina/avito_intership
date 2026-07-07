from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.features.stats.schemas import StatsResponse
from app.features.stats.service import get_stats

router = APIRouter(prefix="/stats", tags=["Stats"])


@router.get("", response_model=StatsResponse)
async def read_stats(session: AsyncSession = Depends(get_db)):
    return await get_stats(session)
