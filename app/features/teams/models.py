from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.features.shared.models import Base

if TYPE_CHECKING:
    from app.features.users.models import User


class Team(Base):
    __tablename__ = "teams"

    team_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)

    users: Mapped[list[User]] = relationship(back_populates="team", cascade="save-update")
