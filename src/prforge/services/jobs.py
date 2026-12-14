from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from prforge.models import Job
from prforge.schemas.task import Task


def create_job(task: Task, session: Session) -> Job | None:
    job = Job(
        event_id=task.event_id,
        text=task.text,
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
