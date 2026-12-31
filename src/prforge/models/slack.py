from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prforge.database import Base


class SlackInstallation(Base):
    __tablename__ = "slack_installations"

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[str] = mapped_column(String(50), unique=True)
    team_name: Mapped[str] = mapped_column(String(255))
    bot_token: Mapped[str | None] = mapped_column(Text)
    installed_by: Mapped[str] = mapped_column(String(50))
    approved: Mapped[bool] = mapped_column(default=False)
    allowed_users: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
