"""Needs a real PostgreSQL database: set TEST_DATABASE_URL to run it."""

from uuid import uuid4

from sqlalchemy import delete, func, select

from prforge.enums import JobStatus
from prforge.models import Job
from prforge.schemas.task import SlackReply, Task
from prforge.services.jobs import create_job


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
