import logging
import tempfile
from datetime import UTC, datetime

from prforge.config.log import setup_logging
from prforge.database import SessionLocal
from prforge.enums import JobStatus
from prforge.exceptions import AIError
from prforge.models import Job
from prforge.providers.github import open_pull_request
from prforge.services.ai import run_agent, write_pr_text
from prforge.services.git import clone_repo, commit_and_push, stage_changes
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
                summary = run_agent(repo_dir, job.text, job_id)
                diff = stage_changes(repo_dir)
                if not diff:
                    raise AIError("AI made no changes")
                job.engine = "opencode"
                text = write_pr_text(job.text, diff, summary)
                commit_and_push(repo_dir, work_branch, text.get("commit_message"))
                job.pr_url = open_pull_request(
                    job.repo,
                    work_branch,
                    base_branch,
                    text.get("pr_title"),
                    text.get("pr_body"),
                )
                logger.info("Job %s: PR opened %s", job_id, job.pr_url)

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
