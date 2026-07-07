from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.features.shared.models import Base

if TYPE_CHECKING:
    from app.features.pull_requests.models import PRReviewer, PullRequest
    from app.features.teams.models import Team


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_team_active_user", "team_id", "is_active", "user_id"),
    )

    user_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.team_id", ondelete="RESTRICT"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="true", default=True
    )

    team: Mapped[Team] = relationship(back_populates="users")
    authored_prs: Mapped[list[PullRequest]] = relationship(back_populates="author")
    review_links: Mapped[list[PRReviewer]] = relationship(back_populates="user")
