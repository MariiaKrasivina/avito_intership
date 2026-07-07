from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.features.pull_requests.schemas import (
    CreatePullRequestRequest,
    CreatePullRequestResponse,
    GetPullRequestResponse,
    MergePullRequestRequest,
    MergePullRequestResponse,
    ReassignPullRequestRequest,
    ReassignPullRequestResponse,
)
from app.features.pull_requests.service import (
    create_pull_request,
    get_pull_request,
    merge_pull_request,
    reassign_pull_request,
)

router = APIRouter(prefix="/pullRequest", tags=["PullRequests"])


class MergePayload(BaseModel):
    user_id: str


class ReassignPayload(BaseModel):
    old_user_id: str


@router.post("", response_model=CreatePullRequestResponse, status_code=201)
async def create_pr(
    payload: CreatePullRequestRequest, session: AsyncSession = Depends(get_db)
):
    return await create_pull_request(session, payload)


@router.get("/{pr_id}", response_model=GetPullRequestResponse)
async def get_pr(pr_id: int, session: AsyncSession = Depends(get_db)):
    return await get_pull_request(session, pr_id)


@router.post("/{pr_id}/merge", response_model=MergePullRequestResponse)
async def merge_pr(pr_id: int, payload: MergePayload, session: AsyncSession = Depends(get_db)):
    request = MergePullRequestRequest(pull_request_id=pr_id, user_id=payload.user_id)
    return await merge_pull_request(session, request)


@router.post("/{pr_id}/reassign", response_model=ReassignPullRequestResponse)
async def reassign_pr(
    pr_id: int, payload: ReassignPayload, session: AsyncSession = Depends(get_db)
):
    request = ReassignPullRequestRequest(pull_request_id=pr_id, old_user_id=payload.old_user_id)
    return await reassign_pull_request(session, request)
