from pydantic import BaseModel


class StatsItem(BaseModel):
    user_id: str
    assignments: int
    pr_count: int


class StatsResponse(BaseModel):
    total_reassignments: int
    assignments_by_user: list[StatsItem]
    pr_count_by_user: list[StatsItem]
