import logging
from datetime import UTC, datetime

from prforge.config.log import setup_logging
from prforge.database import SessionLocal
from prforge.models import Job

setup_logging()

logger = logging.getLogger(__name__)


def run_job(job_id: int):
    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if not job:
            return
        job.status = "running"
        job.started_at = datetime.now(UTC)
        session.commit()

        # work
        try:
            logger.info("job done")

            job.status = "succeeded"
            job.finished_at = datetime.now(UTC)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.exception("Job %s Failed", job_id)
            job.status = "failed"
            job.error = str(e)
            job.finished_at = datetime.now(UTC)
            session.commit()
