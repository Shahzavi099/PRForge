from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from prforge.enums import JobStatus
from prforge.models import Job
from prforge.schemas.task import Task


def create_job(
    task: Task, session: Session, status: JobStatus = JobStatus.QUEUED
) -> Job | None:
    job = Job(
        status=status,
        event_id=task.event_id,
        text=task.text,
        team_id=task.team_id,
        github_installation_id=task.github_installation_id,
        provider=task.provider,
        repo=task.repo,
        branch=task.branch,
        source=task.source,
        requested_by=task.requested_by,
        reply_to=task.reply_to.model_dump(),
    )
    try:
        session.add(job)
        session.commit()
    except IntegrityError:
        session.rollback()
        return None
    return job
