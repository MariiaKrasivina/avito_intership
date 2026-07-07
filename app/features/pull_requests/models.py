from __future__ import annotations

import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.features.shared.models import Base

if TYPE_CHECKING:
    from app.features.users.models import User


class PullRequestStatus(enum.StrEnum):
    OPEN = "OPEN"
    MERGED = "MERGED"


class AssignmentAction(enum.StrEnum):
    ASSIGN = "ASSIGN"
    REASSIGN_OUT = "REASSIGN_OUT"
    REASSIGN_IN = "REASSIGN_IN"


class PullRequest(Base):
    __tablename__ = "pull_requests"
    __table_args__ = (
        CheckConstraint(
            "(status = 'OPEN' AND merged_at IS NULL) OR "
            "(status = 'MERGED' AND merged_at IS NOT NULL)",
            name="ck_pull_requests_status_merged_at_consistency",
        ),
        Index("ix_pull_requests_status_created_at", "status", "created_at"),
    )

    pull_request_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pull_request_name: Mapped[str] = mapped_column(String(255), nullable=False)
    author_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[PullRequestStatus] = mapped_column(
        Enum(PullRequestStatus, name="pull_request_status"),
        nullable=False,
        default=PullRequestStatus.OPEN,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    merged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    author: Mapped[User] = relationship(back_populates="authored_prs")
    reviewers: Mapped[list[PRReviewer]] = relationship(
        back_populates="pull_request", cascade="all, delete-orphan"
    )


class PRReviewer(Base):
    __tablename__ = "pr_reviewers"
    __table_args__ = (
        Index("ix_pr_reviewers_user_id_pull_request_id", "user_id", "pull_request_id"),
    )

    pull_request_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pull_requests.pull_request_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("users.user_id", ondelete="RESTRICT"), primary_key=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    pull_request: Mapped[PullRequest] = relationship(back_populates="reviewers")
    user: Mapped[User] = relationship(back_populates="review_links")


class PRMergeApproval(Base):
    __tablename__ = "pr_merge_approvals"
    __table_args__ = (
        Index(
            "ix_pr_merge_approvals_pull_request_approved_at",
            "pull_request_id",
            "approved_at",
        ),
    )

    pull_request_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pull_requests.pull_request_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    user_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AssignmentEvent(Base):
    __tablename__ = "assignment_events"
    __table_args__ = (
        Index("ix_assignment_events_action_user_id", "action", "user_id"),
        Index("ix_assignment_events_pull_request_created_at", "pull_request_id", "created_at"),
    )

    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pull_request_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("pull_requests.pull_request_id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(
        String(255),
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    action: Mapped[AssignmentAction] = mapped_column(
        Enum(AssignmentAction, name="assignment_action"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
