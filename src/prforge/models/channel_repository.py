from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from prforge.database import Base


class ChannelRepository(Base):
    __tablename__ = "channel_repositories"
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("slack_installations.id", ondelete="CASCADE")
    )
    github_connection_id: Mapped[int] = mapped_column(
        ForeignKey("github_connections.id", ondelete="CASCADE")
    )
    channel_id: Mapped[str] = mapped_column(String(50))
    channel_name: Mapped[str] = mapped_column(String(255))
    repo: Mapped[str] = mapped_column(String(255))

    __table_args__ = (UniqueConstraint("workspace_id", "channel_id"),)
