
import pytest

from app.exceptions import NoCandidateError, NotAssignedError, PRMergedError
from app.features.pull_requests.schemas import (
    CreatePullRequestRequest,
    MergePullRequestRequest,
    ReassignPullRequestRequest,
)
from app.features.pull_requests.service import (
    create_pull_request,
    merge_pull_request,
    pick_random_reviewers,
    reassign_pull_request,
)
from app.features.teams.schemas import Team
from app.features.teams.service import create_team


@pytest.mark.asyncio
async def test_pick_random_reviewers_is_deterministic_with_injected_sampler():
    result = pick_random_reviewers(["u1", "u2", "u3"], 2, sample_fn=lambda items, k: items[:k])
    assert result == ["u1", "u2"]


@pytest.mark.asyncio
async def test_create_pull_request_assigns_available_reviewers(session, monkeypatch):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        ),
    )

    response = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )

    assert response["pr"].assigned_reviewers == ["u2", "u3"]


@pytest.mark.asyncio
async def test_create_pull_request_allows_single_candidate(session, monkeypatch):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
            ],
        ),
    )

    response = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )

    assert response["pr"].assigned_reviewers == ["u2"]


@pytest.mark.asyncio
async def test_reassign_rejects_merged_pr(session, monkeypatch):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        ),
    )

    created = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )
    pr_id = created["pr"].pull_request_id
    await merge_pull_request(
        session,
        MergePullRequestRequest(pull_request_id=pr_id, user_id="u2"),
    )

    await merge_pull_request(
        session,
        MergePullRequestRequest(pull_request_id=pr_id, user_id="u3"),
    )

    with pytest.raises(PRMergedError):
        await reassign_pull_request(
            session,
            ReassignPullRequestRequest(pull_request_id=pr_id, old_user_id="u2"),
        )


@pytest.mark.asyncio
async def test_merge_requires_all_reviewers_to_approve(session, monkeypatch):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        ),
    )

    created = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )
    pr_id = created["pr"].pull_request_id

    first_vote = await merge_pull_request(
        session,
        MergePullRequestRequest(pull_request_id=pr_id, user_id="u2"),
    )
    assert first_vote.pr.status == "OPEN"

    second_vote = await merge_pull_request(
        session,
        MergePullRequestRequest(pull_request_id=pr_id, user_id="u3"),
    )
    assert second_vote.pr.status == "MERGED"


@pytest.mark.asyncio
async def test_reassign_rejects_unassigned_user(session, monkeypatch):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        ),
    )

    created = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )
    pr_id = created["pr"].pull_request_id

    with pytest.raises(NotAssignedError):
        await reassign_pull_request(
            session,
            ReassignPullRequestRequest(pull_request_id=pr_id, old_user_id="u999"),
        )


@pytest.mark.asyncio
async def test_reassign_rejects_when_no_candidate_exists(session, monkeypatch):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
            ],
        ),
    )

    created = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )
    pr_id = created["pr"].pull_request_id

    with pytest.raises(NoCandidateError):
        await reassign_pull_request(
            session,
            ReassignPullRequestRequest(pull_request_id=pr_id, old_user_id="u2"),
        )


@pytest.mark.asyncio
async def test_reassign_removes_reviewer_when_no_replacement_but_active_reviewer_remains(
    session, monkeypatch
):
    monkeypatch.setattr(
        "app.features.pull_requests.service.pick_random_reviewers",
        lambda candidates, k, sample_fn=None: candidates[:k],
    )

    await create_team(
        session,
        Team(
            team_name="backend",
            members=[
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        ),
    )

    created = await create_pull_request(
        session,
        CreatePullRequestRequest(
            pull_request_name="Add feature",
            author_id="u1",
        ),
    )
    pr_id = created["pr"].pull_request_id

    response = await reassign_pull_request(
        session,
        ReassignPullRequestRequest(pull_request_id=pr_id, old_user_id="u2"),
    )

    assert response.replaced_by is None
    assert response.pr.assigned_reviewers == ["u3"]
