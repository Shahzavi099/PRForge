"""rename job statuses

Revision ID: 65bec8099367
Revises: 96585af640dd
Create Date: 2026-12-18 14:00:15.830066

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '65bec8099367'
down_revision: Union[str, Sequence[str], None] = '96585af640dd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# old value → new value (see prforge/enums.py JobStatus).
# Values are written here on purpose, not imported from JobStatus:
# a migration must keep working even if the enum changes later.
RENAMES = {
    "waiting_branch": "pending",
    "running": "processing",
    "succeeded": "completed",
}


def upgrade() -> None:
    """Rename old job status values to the JobStatus enum values."""
    for old, new in RENAMES.items():
        op.execute(
            sa.text("UPDATE jobs SET status = :new WHERE status = :old").bindparams(
                old=old, new=new
            )
        )


def downgrade() -> None:
    """Put the old status values back."""
    for old, new in RENAMES.items():
        op.execute(
            sa.text("UPDATE jobs SET status = :old WHERE status = :new").bindparams(
                old=old, new=new
            )
        )
