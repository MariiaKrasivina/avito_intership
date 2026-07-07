from __future__ import annotations

import os
import random
from threading import Lock
from typing import Any

import gevent
from locust import HttpUser, constant_throughput, events, task
from locust.runners import Runner

if os.getenv("LOCUST_DISABLE_CPU_MONITOR", "1") == "1":

    def _monitor_cpu_and_memory_stub(self):
        while True:
            self.current_cpu_usage = 0.0
            self.current_memory_usage = 0.0
            gevent.sleep(5)

    Runner.monitor_cpu_and_memory = _monitor_cpu_and_memory_stub

MAX_TEAMS = 20
USERS_PER_TEAM = 10
MAX_USERS = MAX_TEAMS * USERS_PER_TEAM
TARGET_RPS = 5.0
SLI_RESPONSE_TIME_MS = 300.0
SLI_SUCCESS_RATIO = 0.999

_seed_lock = Lock()
_seed_done = False
_all_user_ids: list[str] = []
_all_team_names: list[str] = []


def _build_team_payload(team_idx: int) -> dict:
    members = []
    for user_idx in range(USERS_PER_TEAM):
        global_idx = team_idx * USERS_PER_TEAM + user_idx + 1
        members.append(
            {
                "user_id": f"u{global_idx:03d}",
                "username": f"user_{global_idx:03d}",
                "is_active": True,
            }
        )
    return {
        "team_name": f"team_{team_idx + 1:02d}",
        "members": members,
    }


@events.quitting.add_listener
def check_sli(environment, **_kwargs):
    total = environment.stats.total
    fail_ratio = total.fail_ratio or 0.0
    success_ratio = 1.0 - fail_ratio
    p95_ms = total.get_response_time_percentile(0.95)

    if success_ratio < SLI_SUCCESS_RATIO or p95_ms > SLI_RESPONSE_TIME_MS:
        environment.process_exit_code = 1
    else:
        environment.process_exit_code = 0


class PRReviewerUser(HttpUser):
    wait_time = constant_throughput(TARGET_RPS)

    def _ensure_seeded(self):
        global _seed_done
        if _seed_done:
            return
        with _seed_lock:
            if _seed_done:
                return
            for team_idx in range(MAX_TEAMS):
                payload = _build_team_payload(team_idx)
                self._request_with_expected_statuses(
                    "POST",
                    "/api/v1/team",
                    expected={201, 400},
                    name="/api/v1/team",
                    json=payload,
                )
                _all_user_ids.extend(member["user_id"] for member in payload["members"])
                _all_team_names.append(payload["team_name"])

            # Deduplicate while preserving order in case test restarted.
            seen = set[Any]()
            _all_user_ids[:] = [uid for uid in _all_user_ids if not (uid in seen or seen.add(uid))]
            team_seen = set[Any]()
            _all_team_names[:] = [
                team_name
                for team_name in _all_team_names
                if not (team_name in team_seen or team_seen.add(team_name))
            ]
            _seed_done = True

    def on_start(self):
        self._ensure_seeded()
        self.last_pr_id = None
        self.last_reviewers: list[str] = []
        if not _all_user_ids:
            raise RuntimeError("No users seeded for load test.")

    def _random_user(self) -> str:
        return random.choice(_all_user_ids)

    def _random_team(self) -> str:
        return random.choice(_all_team_names)

    def _request_with_expected_statuses(
        self, method: str, url: str, *, expected: set[int], **kwargs
    ):
        with self.client.request(method, url, catch_response=True, **kwargs) as response:
            if response.status_code not in expected:
                response.failure(
                    f"Unexpected status {response.status_code} for {method} {url}: {response.text}"
                )
            else:
                response.success()
            return response

    @task(4)
    def create_pr(self):
        response = self._request_with_expected_statuses(
            "POST",
            "/api/v1/pullRequest",
            expected={201},
            json={
                "pull_request_name": "Load test PR",
                "author_id": self._random_user(),
            },
        )
        if response.status_code == 201:
            payload = response.json()
            pr_payload = payload.get("pr", {})
            self.last_pr_id = pr_payload.get("pull_request_id")
            self.last_reviewers = pr_payload.get("assigned_reviewers", [])

    @task(2)
    def get_pr(self):
        if self.last_pr_id is None:
            return
        self._request_with_expected_statuses(
            "GET",
            f"/api/v1/pullRequest/{self.last_pr_id}",
            expected={200},
        )

    @task(2)
    def reassign(self):
        if self.last_pr_id is None or not self.last_reviewers:
            return
        old_user_id = random.choice(self.last_reviewers)
        response = self._request_with_expected_statuses(
            "POST",
            f"/api/v1/pullRequest/{self.last_pr_id}/reassign",
            expected={200, 409},
            json={"old_user_id": old_user_id},
        )
        if response.status_code == 200:
            payload = response.json()
            pr_payload = payload.get("pr", {})
            self.last_reviewers = pr_payload.get("assigned_reviewers", self.last_reviewers)

    @task(2)
    def merge(self):
        if self.last_pr_id is None or not self.last_reviewers:
            return
        self._request_with_expected_statuses(
            "POST",
            f"/api/v1/pullRequest/{self.last_pr_id}/merge",
            expected={200, 409},
            json={"user_id": random.choice(self.last_reviewers)},
        )

    @task(2)
    def get_review(self):
        self._request_with_expected_statuses(
            "GET", f"/api/v1/users/{self._random_user()}/reviews", expected={200}
        )

    @task(1)
    def set_user_active(self):
        # Bias toward activating users to keep candidate pool healthy.
        self._request_with_expected_statuses(
            "PATCH",
            f"/api/v1/users/{self._random_user()}/active",
            expected={200},
            json={"is_active": random.random() < 0.8},
        )

    @task(1)
    def get_team(self):
        self._request_with_expected_statuses(
            "GET",
            f"/api/v1/team/{self._random_team()}",
            expected={200},
        )

    @task(1)
    def deactivate_team(self):
        self._request_with_expected_statuses(
            "POST",
            f"/api/v1/team/{self._random_team()}/deactivate",
            expected={200},
        )

    @task(1)
    def stats(self):
        self._request_with_expected_statuses("GET", "/api/v1/stats", expected={200})

    @task(1)
    def health(self):
        self._request_with_expected_statuses("GET", "/api/v1/health", expected={200})
