from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.features.teams.schemas import (
    DeactivateTeamResponse,
    Team,
    TeamAddResponse,
)
from app.features.teams.service import (
    create_team,
    get_team,
)
from app.features.teams.service import (
    deactivate_team as deactivate_team_service,
)

router = APIRouter(prefix="/team", tags=["Teams"])


@router.post("", response_model=TeamAddResponse, status_code=201)
async def add_team(payload: Team, session: AsyncSession = Depends(get_db)):
    return await create_team(session, payload)


@router.get("/{team_name}", response_model=Team)
async def read_team(team_name: str, session: AsyncSession = Depends(get_db)):
    return await get_team(session, team_name)


@router.post("/{team_name}/deactivate", response_model=DeactivateTeamResponse)
async def deactivate_team(team_name: str, session: AsyncSession = Depends(get_db)):
    return await deactivate_team_service(session, team_name)
