from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PullRequestShort(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    pull_request_id: int
    pull_request_name: str
    author_id: str
    status: str


class PullRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    pull_request_id: int
    pull_request_name: str
    author_id: str
    status: str
    assigned_reviewers: list[str] = Field(default_factory=list)
    created_at: datetime | None = Field(default=None, alias="createdAt")
    merged_at: datetime | None = Field(default=None, alias="mergedAt")


class CreatePullRequestRequest(BaseModel):
    pull_request_name: str
    author_id: str


class CreatePullRequestResponse(BaseModel):
    pr: PullRequest


class GetPullRequestRequest(BaseModel):
    pull_request_id: int


class GetPullRequestResponse(BaseModel):
    pr: PullRequest


class MergePullRequestRequest(BaseModel):
    pull_request_id: int
    user_id: str


class MergePullRequestResponse(BaseModel):
    pr: PullRequest


class ReassignPullRequestRequest(BaseModel):
    pull_request_id: int
    old_user_id: str


class ReassignPullRequestResponse(BaseModel):
    pr: PullRequest
    replaced_by: str | None
