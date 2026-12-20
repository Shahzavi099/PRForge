import logging
import tempfile
from datetime import UTC, datetime

from prforge.config.log import setup_logging
from prforge.database import SessionLocal
from prforge.enums import JobStatus
from prforge.models import Job
from prforge.providers.github import open_pull_request
from prforge.services.git import clone_repo, commit_and_push
from prforge.services.slack_client import post_message

setup_logging()

logger = logging.getLogger(__name__)


def run_job(job_id: int):
    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if not job:
            return
        job.status = JobStatus.PROCESSING
        job.started_at = datetime.now(UTC)
        session.commit()

        # work
        try:
            with tempfile.TemporaryDirectory(prefix=f"prforge-{job_id}-") as folder:
                work_branch = f"prforge/slack-{job_id}"
                repo_dir, work_branch, base_branch = clone_repo(
                    job.repo, folder, work_branch
                )
                (repo_dir / "PRFORGE_TEST.md").write_text(f"{job_id}: {job.text}")
                commit_and_push(repo_dir, work_branch, f"PRForge: {job.text}")
                job.pr_url = open_pull_request(
                    job.repo,
                    work_branch,
                    base_branch,
                    f"PRForge: {job.text}",
                    "Opened by PRForge",
                )
                logger.info("Job %s: repo ready at %s", job_id, repo_dir)

            job.status = JobStatus.COMPLETED
            job.finished_at = datetime.now(UTC)
            session.commit()
            post_message(
                job.reply_to["channel"],
                job.reply_to["thread_ts"],
                f"✅ PR ready: <{job.pr_url}|View pull request>",
            )
        except Exception as e:
            session.rollback()
            logger.exception("Job %s Failed", job_id)
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.finished_at = datetime.now(UTC)
            session.commit()
            post_message(
                job.reply_to["channel"],
                job.reply_to["thread_ts"],
                f"❌ Failed : {str(e).splitlines()[0][:200]}",
            )
