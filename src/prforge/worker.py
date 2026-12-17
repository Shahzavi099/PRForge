import logging
import tempfile
from datetime import UTC, datetime

from prforge.config.log import setup_logging
from prforge.database import SessionLocal
from prforge.models import Job
from prforge.services.git import clone_repo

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
            with tempfile.TemporaryDirectory(prefix=f"prforge-{job_id}-") as folder:
                work_branch = f"prforge/slack-{job_id}"
                repo_dir = clone_repo(job.repo, folder, job.branch, work_branch)
                logger.info("Job %s: repo ready at %s", job_id, repo_dir)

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
