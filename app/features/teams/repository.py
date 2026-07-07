from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.teams.models import Team
from app.features.users.models import User


class TeamRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_name(self, team_name: str) -> Team | None:
        result = await self.session.execute(select(Team).where(Team.team_name == team_name))
        return result.scalar_one_or_none()

    async def add_team(self, team_name: str) -> Team:
        team = Team(team_name=team_name)
        self.session.add(team)
        await self.session.flush()
        return team

    async def upsert_member(
        self, *, team_id: int, user_id: str, username: str, is_active: bool
    ) -> None:
        await self.session.merge(
            User(
                user_id=user_id,
                username=username,
                team_id=team_id,
                is_active=is_active,
            )
        )

    async def list_members(self, team_id: int) -> list[User]:
        result = await self.session.execute(
            select(User).where(User.team_id == team_id).order_by(User.user_id)
        )
        return list(result.scalars())

    async def deactivate_members(self, team_id: int) -> int:
        result = await self.session.execute(
            update(User).where(User.team_id == team_id).values(is_active=False)
        )
        return result.rowcount or 0
