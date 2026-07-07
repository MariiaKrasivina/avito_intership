from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.features.pull_requests.models import (
    AssignmentAction,
    AssignmentEvent,
    PRMergeApproval,
    PRReviewer,
    PullRequest,
)
from app.features.users.models import User


class PullRequestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_pull_request(
        self, pull_request_id: int, *, with_reviewers: bool = True, for_update: bool = False
    ) -> PullRequest | None:
        query = select(PullRequest).where(PullRequest.pull_request_id == pull_request_id)
        if with_reviewers:
            query = query.options(selectinload(PullRequest.reviewers))
        if for_update:
            query = query.with_for_update()
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_user(self, user_id: str) -> User | None:
        return await self.session.get(User, user_id)

    async def list_active_team_candidates(
        self, *, team_id: int, excluded_ids: set[str]
    ) -> list[str]:
        filters = [User.team_id == team_id, User.is_active.is_(True)]
        if excluded_ids:
            filters.append(~User.user_id.in_(excluded_ids))
        query = select(User.user_id).where(*filters).order_by(User.user_id)
        result = await self.session.execute(query)
        return list[str](result.scalars().all())

    async def add_pull_request(self, pull_request: PullRequest) -> None:
        self.session.add(pull_request)
        await self.session.flush()

    def add_reviewer(self, *, pull_request_id: int, user_id: str) -> None:
        self.session.add(PRReviewer(pull_request_id=pull_request_id, user_id=user_id))

    def add_assignment_event(
        self, *, pull_request_id: int, user_id: str, action: AssignmentAction
    ) -> None:
        self.session.add(
            AssignmentEvent(
                pull_request_id=pull_request_id,
                user_id=user_id,
                action=action,
            )
        )

    async def replace_reviewer(
        self, *, pull_request_id: int, old_user_id: str, new_user_id: str
    ) -> bool:
        delete_result = await self.session.execute(
            delete(PRReviewer).where(
                PRReviewer.pull_request_id == pull_request_id,
                PRReviewer.user_id == old_user_id,
            )
        )
        if not delete_result.rowcount:
            return False

        try:
            async with self.session.begin_nested():
                self.session.add(PRReviewer(pull_request_id=pull_request_id, user_id=new_user_id))
                await self.session.flush()
        except IntegrityError:
            return False
        return True

    async def remove_reviewer(self, *, pull_request_id: int, user_id: str) -> None:
        await self.session.execute(
            delete(PRReviewer).where(
                PRReviewer.pull_request_id == pull_request_id,
                PRReviewer.user_id == user_id,
            )
        )

    async def list_reviewer_ids(self, pull_request_id: int) -> list[str]:
        result = await self.session.execute(
            select(PRReviewer.user_id)
            .where(PRReviewer.pull_request_id == pull_request_id)
            .order_by(PRReviewer.user_id)
        )
        return list(result.scalars().all())

    async def add_merge_approval(self, *, pull_request_id: int, user_id: str) -> None:
        table = PRMergeApproval.__table__
        payload = {"pull_request_id": pull_request_id, "user_id": user_id}
        dialect = self.session.bind.dialect.name if self.session.bind is not None else ""

        if dialect == "postgresql":
            stmt = pg_insert(table).values(**payload).on_conflict_do_nothing()
            await self.session.execute(stmt)
            return
        if dialect == "sqlite":
            stmt = sqlite_insert(table).values(**payload).on_conflict_do_nothing()
            await self.session.execute(stmt)
            return

        try:
            async with self.session.begin_nested():
                self.session.add(PRMergeApproval(**payload))
                await self.session.flush()
        except IntegrityError:
            # для идемпотентности
            pass

    async def count_merge_approvals(self, pull_request_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(PRMergeApproval)
            .where(PRMergeApproval.pull_request_id == pull_request_id)
        )
        return int(result.scalar_one())
