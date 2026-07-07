from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError, TeamExistsError
from app.features.teams.repository import TeamRepository
from app.features.teams.schemas import (
    DeactivateTeamResponse,
    TeamAddResponse,
    TeamMember,
)
from app.features.teams.schemas import (
    Team as TeamSchema,
)


class TeamRepositoryProtocol(Protocol):
    async def get_by_name(self, team_name: str): ...
    async def add_team(self, team_name: str): ...
    async def upsert_member(
        self, *, team_id: int, user_id: str, username: str, is_active: bool
    ) -> None: ...
    async def list_members(self, team_id: int): ...
    async def deactivate_members(self, team_id: int) -> int: ...


TeamRepositoryFactory = Callable[[AsyncSession], TeamRepositoryProtocol]


def default_repository_factory(session: AsyncSession) -> TeamRepositoryProtocol:
    return TeamRepository(session)


def normalize_team_name(raw_name: str) -> str:
    return raw_name.strip().lower().capitalize()


async def create_team(
    session: AsyncSession,
    team: TeamSchema,
    repository_factory: TeamRepositoryFactory = default_repository_factory,
) -> TeamAddResponse:
    repository = repository_factory(session)
    async with session.begin():
        normalized_team_name = normalize_team_name(team.team_name)
        existing_team = await repository.get_by_name(normalized_team_name)
        if existing_team is not None:
            raise TeamExistsError()

        new_team = await repository.add_team(normalized_team_name)
        for member in team.members:
            await repository.upsert_member(
                team_id=new_team.team_id,
                user_id=member.user_id,
                username=member.username,
                is_active=member.is_active,
            )
    return TeamAddResponse(team=TeamSchema(team_name=normalized_team_name, members=team.members))


async def get_team(
    session: AsyncSession,
    team_name: str,
    repository_factory: TeamRepositoryFactory = default_repository_factory,
) -> TeamSchema:
    repository = repository_factory(session)
    normalized_team_name = normalize_team_name(team_name)
    team = await repository.get_by_name(normalized_team_name)
    if team is None:
        raise NotFoundError("team not found")

    rows = await repository.list_members(team.team_id)
    members = [
        TeamMember(user_id=row.user_id, username=row.username, is_active=row.is_active)
        for row in rows
    ]
    return TeamSchema(team_name=team.team_name, members=members)


async def deactivate_team(
    session: AsyncSession,
    team_name: str,
    repository_factory: TeamRepositoryFactory = default_repository_factory,
) -> DeactivateTeamResponse:
    repository = repository_factory(session)
    async with session.begin():
        normalized_team_name = normalize_team_name(team_name)
        team = await repository.get_by_name(normalized_team_name)
        if team is None:
            raise NotFoundError("team not found")
        deactivated_count = await repository.deactivate_members(team.team_id)
    return DeactivateTeamResponse(team_name=team.team_name, deactivated_count=deactivated_count)
