from collections.abc import Callable
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.stats.repository import StatsRepository
from app.features.stats.schemas import StatsItem, StatsResponse


class StatsRepositoryProtocol(Protocol):
    async def assignments_by_user(self) -> list[tuple[str, int]]: ...
    async def pr_count_by_user(self) -> list[tuple[str, int]]: ...
    async def total_reassignments(self) -> int: ...


StatsRepositoryFactory = Callable[[AsyncSession], StatsRepositoryProtocol]


def default_repository_factory(session: AsyncSession) -> StatsRepositoryProtocol:
    return StatsRepository(session)


async def get_stats(
    session: AsyncSession,
    repository_factory: StatsRepositoryFactory = default_repository_factory,
) -> StatsResponse:
    repository = repository_factory(session)
    assignments = await repository.assignments_by_user()
    assignments_by_user = [
        StatsItem(user_id=user_id, assignments=count, pr_count=0)
        for user_id, count in assignments
    ]

    pr_counts = await repository.pr_count_by_user()
    pr_count_by_user = [
        StatsItem(user_id=user_id, assignments=0, pr_count=count)
        for user_id, count in pr_counts
    ]

    total_reassignments = await repository.total_reassignments()
    return StatsResponse(
        total_reassignments=total_reassignments,
        assignments_by_user=assignments_by_user,
        pr_count_by_user=pr_count_by_user,
    )