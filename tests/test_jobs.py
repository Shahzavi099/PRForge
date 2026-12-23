"""Needs a real PostgreSQL database: set TEST_DATABASE_URL to run it."""

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from conftest import TEST_DATABASE_URL
from sqlalchemy import delete, func, select

from prforge.database import SessionLocal
from prforge.enums import JobStatus
from prforge.models import Job
from prforge.schemas.task import SlackReply, Task
from prforge.services.jobs import create_job

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL is not set"
)


@pytest.fixture
def session():
    # Creates the tables with the real migrations
    root = Path(__file__).parent.parent
    command.upgrade(Config(root / "alembic.ini"), "head")
    with SessionLocal() as session:
        yield session


def test_same_slack_event_creates_only_one_job(session):
    task = Task(
        text="fix the bug",
        repo="owner/repo",
        provider="github",
        source="slack",
        event_id=f"test-{uuid4()}",
        requested_by="U_ALLOWED",
        reply_to=SlackReply(channel="C_LINKED", thread_ts="100.1"),
    )
    same_event = Job.event_id == task.event_id
    try:
        job = create_job(task, session)
        assert job.status == JobStatus.QUEUED
        assert create_job(task, session) is None
        count = select(func.count()).select_from(Job).where(same_event)
        assert session.scalar(count) == 1
    finally:
        session.execute(delete(Job).where(same_event))
        session.commit()
