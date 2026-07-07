# Load Test Targets

The load profile is configured in `load_test/locustfile.py` and `Makefile`:

- data volume: up to 20 teams / 200 users (seeded automatically)
- target throughput: 5 RPS
- SLI response time: p95 <= 300 ms
- SLI success ratio: >= 99.9%
- endpoint coverage in one run:
  - `GET /api/v1/health`
  - `POST /api/v1/team`
  - `GET /api/v1/team/{team_name}`
  - `POST /api/v1/team/{team_name}/deactivate`
  - `PATCH /api/v1/users/{user_id}/active`
  - `GET /api/v1/users/{user_id}/reviews`
  - `POST /api/v1/pullRequest`
  - `GET /api/v1/pullRequest/{pr_id}`
  - `POST /api/v1/pullRequest/{pr_id}/merge`
  - `POST /api/v1/pullRequest/{pr_id}/reassign`
  - `GET /api/v1/stats`

Run:

```bash
make load-test
```

Locust exits with non-zero status code when SLI thresholds are violated.
