from sqlalchemy import BigInteger, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from prforge.database import Base


class GithubConnection(Base):
    __tablename__ = "github_connections"

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("slack_installations.id", ondelete="CASCADE")
    )
    installation_id: Mapped[int] = mapped_column(BigInteger)
    account: Mapped[str] = mapped_column(String(255))
    repos: Mapped[list] = mapped_column(JSONB, default=list)

    __table_args__ = (UniqueConstraint("workspace_id", "installation_id"),)
