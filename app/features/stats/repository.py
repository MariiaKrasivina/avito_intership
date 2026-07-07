from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.pull_requests.models import AssignmentAction, AssignmentEvent, PRReviewer


class StatsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def assignments_by_user(self) -> list[tuple[str, int]]:
        result = await self.session.execute(
            select(AssignmentEvent.user_id, func.count())
            .where(
                AssignmentEvent.action.in_([AssignmentAction.ASSIGN, AssignmentAction.REASSIGN_IN])
            )
            .group_by(AssignmentEvent.user_id)
            .order_by(AssignmentEvent.user_id)
        )
        return [(user_id, int(count)) for user_id, count in result.all()]

    async def pr_count_by_user(self) -> list[tuple[str, int]]:
        result = await self.session.execute(
            select(PRReviewer.user_id, func.count(func.distinct(PRReviewer.pull_request_id)))
            .group_by(PRReviewer.user_id)
            .order_by(PRReviewer.user_id)
        )
        return [(user_id, int(count)) for user_id, count in result.all()]

    async def total_reassignments(self) -> int:
        result = await self.session.execute(
            select(func.count()).where(AssignmentEvent.action == AssignmentAction.REASSIGN_IN)
        )
        return int(result.scalar_one())
