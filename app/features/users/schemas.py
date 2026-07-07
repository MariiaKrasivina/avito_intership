from pydantic import BaseModel, ConfigDict


class PullRequestShort(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    pull_request_id: int
    pull_request_name: str
    author_id: str
    status: str


class User(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: str
    username: str
    team_name: str
    is_active: bool


class UserResponse(BaseModel):
    user: User


class SetIsActiveRequest(BaseModel):
    user_id: str
    is_active: bool


class GetReviewResponse(BaseModel):
    user_id: str
    pull_requests: list[PullRequestShort]
