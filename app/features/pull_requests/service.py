from __future__ import annotations

import random
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import (
    NoCandidateError,
    NotAssignedError,
    NotFoundError,
    PRExistsError,
    PRMergedError,
)
from app.features.pull_requests.models import (
    AssignmentAction,
    PullRequest,
    PullRequestStatus,
)
from app.features.pull_requests.repository import PullRequestRepository
from app.features.pull_requests.schemas import (
    GetPullRequestResponse,
    MergePullRequestResponse,
    PullRequestShort,
    ReassignPullRequestResponse,
)
from app.features.pull_requests.schemas import (
    PullRequest as PullRequestSchema,
)


class PullRequestRepositoryProtocol(Protocol):
    async def get_pull_request(
        self, pull_request_id: int, *, with_reviewers: bool = True, for_update: bool = False
    ) -> PullRequest | None: ...
    async def get_user(self, user_id: str): ...
    async def list_active_team_candidates(
        self, *, team_id: int, excluded_ids: set[str]
    ) -> list[str]: ...
    async def add_pull_request(self, pull_request: PullRequest) -> None: ...
    def add_reviewer(self, *, pull_request_id: int, user_id: str) -> None: ...
    def add_assignment_event(
        self, *, pull_request_id: int, user_id: str, action: AssignmentAction
    ) -> None: ...
    async def replace_reviewer(
        self, *, pull_request_id: int, old_user_id: str, new_user_id: str
    ) -> bool: ...
    async def remove_reviewer(self, *, pull_request_id: int, user_id: str) -> None: ...
    async def list_reviewer_ids(self, pull_request_id: int) -> list[str]: ...
    async def add_merge_approval(self, *, pull_request_id: int, user_id: str) -> None: ...
    async def count_merge_approvals(self, pull_request_id: int) -> int: ...


RepositoryFactory = Callable[[AsyncSession], PullRequestRepositoryProtocol]


def default_repository_factory(session: AsyncSession) -> PullRequestRepositoryProtocol:
    return PullRequestRepository(session)


def pick_random_reviewers(
    candidates: list[str], k: int, sample_fn: Callable[[list[str], int], list[str]] | None = None
) -> list[str]:
    if k <= 0 or not candidates:
        return []
    sampler = sample_fn or random.sample
    return sampler(candidates, min(k, len(candidates)))


async def create_pull_request(
    session: AsyncSession,
    payload,
    repository_factory: RepositoryFactory = default_repository_factory,
) -> dict[str, PullRequestSchema]:
    repository = repository_factory(session)
    created_at = datetime.now(UTC)
    assigned: list[str] = []

    try:
        async with session.begin():
            author = await repository.get_user(payload.author_id)
            if author is None:
                raise NotFoundError("author not found")

            candidate_ids = await repository.list_active_team_candidates(
                team_id=author.team_id, excluded_ids={author.user_id}
            )
            assigned = pick_random_reviewers(candidate_ids, 2)

            pr = PullRequest(
                pull_request_name=payload.pull_request_name,
                author_id=payload.author_id,
                status=PullRequestStatus.OPEN,
                created_at=created_at,
            )
            await repository.add_pull_request(pr)

            for reviewer_id in assigned:
                repository.add_reviewer(pull_request_id=pr.pull_request_id, user_id=reviewer_id)
                repository.add_assignment_event(
                    pull_request_id=pr.pull_request_id,
                    user_id=reviewer_id,
                    action=AssignmentAction.ASSIGN,
                )
            return {
                "pr": PullRequestSchema(
                    pull_request_id=pr.pull_request_id,
                    pull_request_name=payload.pull_request_name,
                    author_id=payload.author_id,
                    status=PullRequestStatus.OPEN.value,
                    assigned_reviewers=assigned,
                    createdAt=created_at,
                    mergedAt=None,
                )
            }
    except IntegrityError as exc:
        raise PRExistsError() from exc


async def get_pull_request(
    session: AsyncSession,
    pr_id: int,
    repository_factory: RepositoryFactory = default_repository_factory,
) -> GetPullRequestResponse:
    repository = repository_factory(session)
    pr = await repository.get_pull_request(pr_id)
    if pr is None:
        raise NotFoundError("pull request not found")
    return GetPullRequestResponse(pr=await serialize_pr(session, pr))


async def merge_pull_request(
    session: AsyncSession,
    payload,
    repository_factory: RepositoryFactory = default_repository_factory,
) -> MergePullRequestResponse:
    repository = repository_factory(session)

    async with session.begin():
        pr = await repository.get_pull_request(payload.pull_request_id, for_update=True)
        if pr is None:
            raise NotFoundError("pull request not found")
        if pr.status == PullRequestStatus.MERGED:
            return MergePullRequestResponse(pr=await serialize_pr(session, pr))

        reviewer_ids = sorted({link.user_id for link in pr.reviewers})
        if reviewer_ids:
            if payload.user_id not in reviewer_ids:
                raise NotAssignedError()

            await repository.add_merge_approval(
                pull_request_id=pr.pull_request_id, user_id=payload.user_id
            )
            approval_count = await repository.count_merge_approvals(pr.pull_request_id)
            if approval_count < len(reviewer_ids):
                return MergePullRequestResponse(pr=await serialize_pr(session, pr))

        pr.status = PullRequestStatus.MERGED
        if pr.merged_at is None:
            pr.merged_at = datetime.now(UTC)
        return MergePullRequestResponse(
            pr=PullRequestSchema(
                pull_request_id=pr.pull_request_id,
                pull_request_name=pr.pull_request_name,
                author_id=pr.author_id,
                status=pr.status.value,
                assigned_reviewers=reviewer_ids,
                createdAt=pr.created_at,
                mergedAt=pr.merged_at,
            )
        )


async def reassign_pull_request(
    session: AsyncSession,
    payload,
    repository_factory: RepositoryFactory = default_repository_factory,
) -> ReassignPullRequestResponse:
    repository = repository_factory(session)

    async with session.begin():
        pr = await repository.get_pull_request(payload.pull_request_id, for_update=True)
        if pr is None:
            raise NotFoundError("pull request not found")
        if pr.status == PullRequestStatus.MERGED:
            raise PRMergedError()

        reviewer_map = {link.user_id: link for link in pr.reviewers}
        if payload.old_user_id not in reviewer_map:
            raise NotAssignedError()

        old_user = await repository.get_user(payload.old_user_id)
        if old_user is None:
            raise NotFoundError("reviewer not found")

        assigned_ids = set[str](reviewer_map)
        excluded_ids = assigned_ids | {payload.old_user_id, pr.author_id}
        candidates = await repository.list_active_team_candidates(
            team_id=old_user.team_id, excluded_ids=excluded_ids
        )
        replacements = pick_random_reviewers(candidates, 1)
        remaining_reviewers = sorted(
            user_id for user_id in reviewer_map if user_id != payload.old_user_id
        )
        replacement_id: str | None = None
        if replacements:
            replacement_id = replacements[0]
            replaced = await repository.replace_reviewer(
                pull_request_id=pr.pull_request_id,
                old_user_id=payload.old_user_id,
                new_user_id=replacement_id,
            )
            if not replaced:
                raise NotAssignedError()
            repository.add_assignment_event(
                pull_request_id=pr.pull_request_id,
                user_id=payload.old_user_id,
                action=AssignmentAction.REASSIGN_OUT,
            )
            repository.add_assignment_event(
                pull_request_id=pr.pull_request_id,
                user_id=replacement_id,
                action=AssignmentAction.REASSIGN_IN,
            )
            updated_reviewers = sorted([*remaining_reviewers, replacement_id])
        else:
            active_remaining_reviewers: list[str] = []
            for reviewer_id in remaining_reviewers:
                reviewer = await repository.get_user(reviewer_id)
                if reviewer is not None and reviewer.is_active:
                    active_remaining_reviewers.append(reviewer_id)

            if not active_remaining_reviewers:
                raise NoCandidateError()

            await repository.remove_reviewer(
                pull_request_id=pr.pull_request_id,
                user_id=payload.old_user_id,
            )
            repository.add_assignment_event(
                pull_request_id=pr.pull_request_id,
                user_id=payload.old_user_id,
                action=AssignmentAction.REASSIGN_OUT,
            )
            updated_reviewers = remaining_reviewers

        pr.version += 1

        return ReassignPullRequestResponse(
            pr=PullRequestSchema(
                pull_request_id=pr.pull_request_id,
                pull_request_name=pr.pull_request_name,
                author_id=pr.author_id,
                status=pr.status.value,
                assigned_reviewers=updated_reviewers,
                createdAt=pr.created_at,
                mergedAt=pr.merged_at,
            ),
            replaced_by=replacement_id,
        )


async def serialize_pr(
    session: AsyncSession,
    pr: PullRequest,
    repository_factory: RepositoryFactory = default_repository_factory,
) -> PullRequestSchema:
    repository = repository_factory(session)
    reviewer_ids = await repository.list_reviewer_ids(pr.pull_request_id)
    return PullRequestSchema(
        pull_request_id=pr.pull_request_id,
        pull_request_name=pr.pull_request_name,
        author_id=pr.author_id,
        status=pr.status.value,
        assigned_reviewers=reviewer_ids,
        createdAt=pr.created_at,
        mergedAt=pr.merged_at,
    )


async def serialize_pr_short(pr: PullRequest) -> PullRequestShort:
    return PullRequestShort(
        pull_request_id=pr.pull_request_id,
        pull_request_name=pr.pull_request_name,
        author_id=pr.author_id,
        status=pr.status.value,
    )
