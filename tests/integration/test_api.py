import asyncio

import pytest

API_PREFIX = "/api/v1"


@pytest.mark.asyncio
async def test_happy_path_api_flow(client):
    create_team_response = await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "backend",
            "members": [
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
                {"user_id": "u4", "username": "Dave", "is_active": True},
            ],
        },
    )
    assert create_team_response.status_code == 201

    create_pr_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Add feature",
            "author_id": "u1",
        },
    )
    assert create_pr_response.status_code == 201
    pr_id = create_pr_response.json()["pr"]["pull_request_id"]
    reviewers = create_pr_response.json()["pr"]["assigned_reviewers"]
    assert reviewers

    reassign_response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/reassign",
        json={"old_user_id": reviewers[0]},
    )
    assert reassign_response.status_code == 200
    replaced_by = reassign_response.json()["replaced_by"]
    remaining_reviewer = reviewers[1]

    merge_response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": remaining_reviewer},
    )
    assert merge_response.status_code == 200
    assert merge_response.json()["pr"]["status"] == "OPEN"

    repeat_merge_response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": replaced_by},
    )
    assert repeat_merge_response.status_code == 200
    assert repeat_merge_response.json()["pr"]["status"] == "MERGED"

    review_response = await client.get(f"{API_PREFIX}/users/{reviewers[0]}/reviews")
    assert review_response.status_code == 200


@pytest.mark.asyncio
async def test_invalid_entities_return_not_found(client):
    response = await client.get(f"{API_PREFIX}/team/missing")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_get_pull_request_returns_full_pr(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "backend",
            "members": [
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        },
    )

    create_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Add endpoint",
            "author_id": "u1",
        },
    )
    pr_id = create_response.json()["pr"]["pull_request_id"]
    reviewers = create_response.json()["pr"]["assigned_reviewers"]

    response = await client.get(f"{API_PREFIX}/pullRequest/{pr_id}")

    assert response.status_code == 200
    assert response.json()["pr"]["pull_request_id"] == pr_id
    assert sorted(response.json()["pr"]["assigned_reviewers"]) == sorted(reviewers)


@pytest.mark.asyncio
async def test_merge_vote_is_idempotent_for_same_reviewer(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "backend",
            "members": [
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        },
    )
    create_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Idempotent merge vote",
            "author_id": "u1",
        },
    )
    pr_id = create_response.json()["pr"]["pull_request_id"]
    reviewers = create_response.json()["pr"]["assigned_reviewers"]
    first_reviewer = reviewers[0]

    first_vote = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": first_reviewer},
    )
    second_vote = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": first_reviewer},
    )

    assert first_vote.status_code == 200
    assert second_vote.status_code == 200
    assert first_vote.json()["pr"]["status"] == "OPEN"
    assert second_vote.json()["pr"]["status"] == "OPEN"


@pytest.mark.asyncio
async def test_rest_style_routes_work(client):
    create_team_response = await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "platform",
            "members": [
                {"user_id": "u10", "username": "Jane", "is_active": True},
                {"user_id": "u11", "username": "John", "is_active": True},
            ],
        },
    )
    assert create_team_response.status_code == 201

    get_team_response = await client.get(f"{API_PREFIX}/team/platform")
    assert get_team_response.status_code == 200
    assert get_team_response.json()["team_name"] == "Platform"

    create_pr_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "REST route check",
            "author_id": "u10",
        },
    )
    assert create_pr_response.status_code == 201
    pr_id = create_pr_response.json()["pr"]["pull_request_id"]
    reviewers = create_pr_response.json()["pr"]["assigned_reviewers"]
    assert reviewers

    get_pr_response = await client.get(f"{API_PREFIX}/pullRequest/{pr_id}")
    assert get_pr_response.status_code == 200

    first_vote_response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": reviewers[0]},
    )
    assert first_vote_response.status_code == 200

    get_reviews_response = await client.get(f"{API_PREFIX}/users/u11/reviews")
    assert get_reviews_response.status_code == 200


@pytest.mark.asyncio
async def test_stats_reflect_assignment_events_and_current_reviewers(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "analytics",
            "members": [
                {"user_id": "u100", "username": "Author", "is_active": True},
                {"user_id": "u101", "username": "R1", "is_active": True},
                {"user_id": "u102", "username": "R2", "is_active": True},
                {"user_id": "u103", "username": "R3", "is_active": True},
            ],
        },
    )
    create_pr_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Stats flow",
            "author_id": "u100",
        },
    )
    pr_id = create_pr_response.json()["pr"]["pull_request_id"]
    reviewers = create_pr_response.json()["pr"]["assigned_reviewers"]

    await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/reassign",
        json={"old_user_id": reviewers[0]},
    )

    stats_response = await client.get(f"{API_PREFIX}/stats")
    assert stats_response.status_code == 200
    payload = stats_response.json()

    assert payload["total_reassignments"] == 1
    assert sum(item["assignments"] for item in payload["assignments_by_user"]) == 3
    assert sum(item["pr_count"] for item in payload["pr_count_by_user"]) == 2


@pytest.mark.asyncio
async def test_create_team_duplicate_returns_team_exists(client):
    payload = {
        "team_name": "backend",
        "members": [
            {"user_id": "u1", "username": "Alice", "is_active": True},
            {"user_id": "u2", "username": "Bob", "is_active": True},
        ],
    }
    first = await client.post(f"{API_PREFIX}/team", json=payload)
    second = await client.post(f"{API_PREFIX}/team", json=payload)

    assert first.status_code == 201
    assert second.status_code == 400
    assert second.json()["error"]["code"] == "TEAM_EXISTS"


@pytest.mark.asyncio
async def test_deactivate_team_marks_all_members_inactive(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "qa",
            "members": [
                {"user_id": "u1", "username": "A", "is_active": True},
                {"user_id": "u2", "username": "B", "is_active": True},
                {"user_id": "u3", "username": "C", "is_active": True},
            ],
        },
    )

    deactivate = await client.post(f"{API_PREFIX}/team/qa/deactivate")
    read_team = await client.get(f"{API_PREFIX}/team/qa")

    assert deactivate.status_code == 200
    assert deactivate.json()["deactivated_count"] == 3
    assert all(member["is_active"] is False for member in read_team.json()["members"])


@pytest.mark.asyncio
async def test_deactivate_missing_team_returns_not_found(client):
    response = await client.post(f"{API_PREFIX}/team/no_such_team/deactivate")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_deactivate_team_repeat_call_is_safe(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "repeat_deactivate",
            "members": [
                {"user_id": "u1", "username": "A", "is_active": True},
                {"user_id": "u2", "username": "B", "is_active": True},
            ],
        },
    )

    first = await client.post(f"{API_PREFIX}/team/repeat_deactivate/deactivate")
    second = await client.post(f"{API_PREFIX}/team/repeat_deactivate/deactivate")
    read_team = await client.get(f"{API_PREFIX}/team/repeat_deactivate")

    assert first.status_code == 200
    assert second.status_code == 200
    assert isinstance(first.json()["deactivated_count"], int)
    assert isinstance(second.json()["deactivated_count"], int)
    assert all(member["is_active"] is False for member in read_team.json()["members"])


@pytest.mark.asyncio
async def test_deactivate_team_concurrent_calls_are_safe(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "concurrent_deactivate",
            "members": [
                {"user_id": "u1", "username": "A", "is_active": True},
                {"user_id": "u2", "username": "B", "is_active": True},
                {"user_id": "u3", "username": "C", "is_active": True},
            ],
        },
    )

    async def deactivate_once():
        return await client.post(f"{API_PREFIX}/team/concurrent_deactivate/deactivate")

    first, second = await asyncio.gather(deactivate_once(), deactivate_once())
    read_team = await client.get(f"{API_PREFIX}/team/concurrent_deactivate")

    assert first.status_code == 200
    assert second.status_code == 200
    assert isinstance(first.json()["deactivated_count"], int)
    assert isinstance(second.json()["deactivated_count"], int)
    assert all(member["is_active"] is False for member in read_team.json()["members"])


@pytest.mark.asyncio
async def test_set_user_active_trims_user_id_and_updates_state(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "ops",
            "members": [
                {"user_id": "u1", "username": "A", "is_active": True},
            ],
        },
    )

    response = await client.patch(f"{API_PREFIX}/users/  u1  /active", json={"is_active": False})
    assert response.status_code == 200
    assert response.json()["user"]["is_active"] is False


@pytest.mark.asyncio
async def test_set_user_active_missing_user_returns_not_found(client):
    response = await client.patch(f"{API_PREFIX}/users/missing/active", json={"is_active": False})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_create_pull_request_missing_author_returns_not_found(client):
    response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Missing author",
            "author_id": "u404",
        },
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_merge_missing_pull_request_returns_not_found(client):
    response = await client.post(
        f"{API_PREFIX}/pullRequest/999999/merge",
        json={"user_id": "u1"},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_merge_rejects_user_not_assigned_to_pr(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "backend",
            "members": [
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
                {"user_id": "u3", "username": "Carol", "is_active": True},
            ],
        },
    )
    create_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Merge edge",
            "author_id": "u1",
        },
    )
    pr_id = create_response.json()["pr"]["pull_request_id"]

    response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": "u999"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NOT_ASSIGNED"


@pytest.mark.asyncio
async def test_reassign_without_candidate_returns_no_candidate(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "small",
            "members": [
                {"user_id": "u1", "username": "Alice", "is_active": True},
                {"user_id": "u2", "username": "Bob", "is_active": True},
            ],
        },
    )
    create_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Reassign edge",
            "author_id": "u1",
        },
    )
    pr_id = create_response.json()["pr"]["pull_request_id"]

    response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/reassign",
        json={"old_user_id": "u2"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NO_CANDIDATE"


@pytest.mark.asyncio
async def test_get_reviews_missing_user_returns_not_found(client):
    response = await client.get(f"{API_PREFIX}/users/missing/reviews")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_reassign_is_safe_under_concurrent_requests(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "concurrency",
            "members": [
                {"user_id": "u1", "username": "Author", "is_active": True},
                {"user_id": "u2", "username": "R1", "is_active": True},
                {"user_id": "u3", "username": "R2", "is_active": True},
                {"user_id": "u4", "username": "R3", "is_active": True},
            ],
        },
    )
    create_response = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={
            "pull_request_name": "Concurrent reassign",
            "author_id": "u1",
        },
    )
    assert create_response.status_code == 201
    pr_id = create_response.json()["pr"]["pull_request_id"]
    initial_reviewers = create_response.json()["pr"]["assigned_reviewers"]
    assert len(initial_reviewers) == 2
    old_user_id = initial_reviewers[0]

    async def do_reassign():
        return await client.post(
            f"{API_PREFIX}/pullRequest/{pr_id}/reassign",
            json={"old_user_id": old_user_id},
        )

    first, second = await asyncio.gather(do_reassign(), do_reassign())
    statuses = sorted([first.status_code, second.status_code])
    assert statuses == [200, 409]

    conflict = first if first.status_code == 409 else second
    assert conflict.json()["error"]["code"] in {"NOT_ASSIGNED", "NO_CANDIDATE"}

    pr_response = await client.get(f"{API_PREFIX}/pullRequest/{pr_id}")
    assert pr_response.status_code == 200
    final_reviewers = pr_response.json()["pr"]["assigned_reviewers"]
    assert old_user_id not in final_reviewers
    assert len(final_reviewers) >= 1
    assert len(final_reviewers) == len(set(final_reviewers))


@pytest.mark.asyncio
async def test_reassign_on_merged_pr_returns_pr_merged_conflict(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "merged_reassign",
            "members": [
                {"user_id": "u1", "username": "Author", "is_active": True},
                {"user_id": "u2", "username": "R1", "is_active": True},
                {"user_id": "u3", "username": "R2", "is_active": True},
            ],
        },
    )
    created = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={"pull_request_name": "Merged reassign", "author_id": "u1"},
    )
    pr_id = created.json()["pr"]["pull_request_id"]
    reviewers = created.json()["pr"]["assigned_reviewers"]

    await client.post(f"{API_PREFIX}/pullRequest/{pr_id}/merge", json={"user_id": reviewers[0]})
    await client.post(f"{API_PREFIX}/pullRequest/{pr_id}/merge", json={"user_id": reviewers[1]})

    response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/reassign",
        json={"old_user_id": reviewers[0]},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PR_MERGED"


@pytest.mark.asyncio
async def test_merge_is_idempotent_after_merged_even_for_non_reviewer(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "merged_idempotent",
            "members": [
                {"user_id": "u1", "username": "Author", "is_active": True},
                {"user_id": "u2", "username": "R1", "is_active": True},
                {"user_id": "u3", "username": "R2", "is_active": True},
            ],
        },
    )
    created = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={"pull_request_name": "Merge idempotent", "author_id": "u1"},
    )
    pr_id = created.json()["pr"]["pull_request_id"]
    reviewers = created.json()["pr"]["assigned_reviewers"]

    await client.post(f"{API_PREFIX}/pullRequest/{pr_id}/merge", json={"user_id": reviewers[0]})
    await client.post(f"{API_PREFIX}/pullRequest/{pr_id}/merge", json={"user_id": reviewers[1]})

    response = await client.post(
        f"{API_PREFIX}/pullRequest/{pr_id}/merge",
        json={"user_id": "u1"},
    )
    assert response.status_code == 200
    assert response.json()["pr"]["status"] == "MERGED"


@pytest.mark.asyncio
async def test_concurrent_duplicate_merge_vote_is_safe_and_idempotent(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "merge_concurrency_one",
            "members": [
                {"user_id": "u1", "username": "Author", "is_active": True},
                {"user_id": "u2", "username": "R1", "is_active": True},
                {"user_id": "u3", "username": "R2", "is_active": True},
            ],
        },
    )
    created = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={"pull_request_name": "Concurrent duplicate merge", "author_id": "u1"},
    )
    pr_id = created.json()["pr"]["pull_request_id"]
    reviewer = created.json()["pr"]["assigned_reviewers"][0]

    async def vote_once():
        return await client.post(
            f"{API_PREFIX}/pullRequest/{pr_id}/merge",
            json={"user_id": reviewer},
        )

    first, second = await asyncio.gather(vote_once(), vote_once())
    assert first.status_code == 200
    assert second.status_code == 200

    pr_response = await client.get(f"{API_PREFIX}/pullRequest/{pr_id}")
    assert pr_response.status_code == 200
    assert pr_response.json()["pr"]["status"] == "OPEN"


@pytest.mark.asyncio
async def test_concurrent_two_distinct_merge_votes_eventually_merge_pr(client):
    await client.post(
        f"{API_PREFIX}/team",
        json={
            "team_name": "merge_concurrency_two",
            "members": [
                {"user_id": "u1", "username": "Author", "is_active": True},
                {"user_id": "u2", "username": "R1", "is_active": True},
                {"user_id": "u3", "username": "R2", "is_active": True},
            ],
        },
    )
    created = await client.post(
        f"{API_PREFIX}/pullRequest",
        json={"pull_request_name": "Concurrent merge", "author_id": "u1"},
    )
    pr_id = created.json()["pr"]["pull_request_id"]
    r1, r2 = created.json()["pr"]["assigned_reviewers"]

    async def vote(user_id: str):
        return await client.post(
            f"{API_PREFIX}/pullRequest/{pr_id}/merge",
            json={"user_id": user_id},
        )

    first, second = await asyncio.gather(vote(r1), vote(r2))
    assert first.status_code == 200
    assert second.status_code == 200

    pr_response = await client.get(f"{API_PREFIX}/pullRequest/{pr_id}")
    assert pr_response.status_code == 200
    assert pr_response.json()["pr"]["status"] == "MERGED"
