from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.features.pull_requests.models import PRReviewer, PullRequest
from app.features.users.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_with_team(self, user_id: str) -> User | None:
        result = await self.session.execute(
            select(User).options(selectinload(User.team)).where(User.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_user(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    async def list_review_pull_requests(self, user_id: str) -> list[PullRequest]:
        result = await self.session.execute(
            select(PullRequest)
            .join(PRReviewer, PRReviewer.pull_request_id == PullRequest.pull_request_id)
            .where(PRReviewer.user_id == user_id)
            .order_by(PullRequest.created_at)
        )
        return list(result.scalars().unique().all())
