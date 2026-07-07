from collections.abc import Callable
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.features.users.models import User
from app.features.users.repository import UserRepository
from app.features.users.schemas import (
    GetReviewResponse,
    PullRequestShort,
    UserResponse,
)
from app.features.users.schemas import (
    User as UserSchema,
)


class UserRepositoryProtocol(Protocol):
    async def get_user_with_team(self, user_id: str) -> User | None: ...
    async def get_user(self, user_id: str) -> User | None: ...
    async def list_review_pull_requests(self, user_id: str): ...


UserRepositoryFactory = Callable[[AsyncSession], UserRepositoryProtocol]


def default_repository_factory(session: AsyncSession) -> UserRepositoryProtocol:
    return UserRepository(session)


async def set_user_active(
    session: AsyncSession,
    user_id: str,
    is_active: bool,
    repository_factory: UserRepositoryFactory = default_repository_factory,
) -> UserResponse:
    repository = repository_factory(session)
    async with session.begin():
        user_id = user_id.strip()
        user = await repository.get_user_with_team(user_id)
        if user is None:
            raise NotFoundError("user not found")
        user.is_active = is_active
    return UserResponse(
        user=UserSchema(
            user_id=user.user_id,
            username=user.username,
            team_name=user.team.team_name,
            is_active=user.is_active,
        )
    )


async def get_user_reviews(
    session: AsyncSession,
    user_id: str,
    repository_factory: UserRepositoryFactory = default_repository_factory,
) -> GetReviewResponse:
    repository = repository_factory(session)
    user_id = user_id.strip()
    user = await repository.get_user(user_id)
    if user is None:
        raise NotFoundError("user not found")
    pull_requests = await repository.list_review_pull_requests(user_id)
    prs = [
        PullRequestShort(
            pull_request_id=pr.pull_request_id,
            pull_request_name=pr.pull_request_name,
            author_id=pr.author_id,
            status=pr.status.value,
        )
        for pr in pull_requests
    ]
    return GetReviewResponse(user_id=user_id, pull_requests=prs)
