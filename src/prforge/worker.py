import logging
import tempfile
from datetime import UTC, datetime
from uuid import uuid4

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


def save_result(job_id: int, **values):
    """Open a new session, save the job's result, and close it."""
    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if not job:
            return
        for name, value in values.items():
            setattr(job, name, value)
        job.finished_at = datetime.now(UTC)
        session.commit()


def run_job(job_id: int):
    # Copy what we need, then close the session
    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if not job:
            return
        repo = job.repo
        task_text = job.text
        reply_to = job.reply_to
        job.status = JobStatus.PROCESSING
        job.started_at = datetime.now(UTC)
        session.commit()

    # No database connection is held here: the AI can take many minutes,
    # and a hosted database may close a connection that stays quiet that long
    try:
        with tempfile.TemporaryDirectory(prefix=f"prforge-{job_id}-") as folder:
            work_branch = f"prforge/slack-{job_id}-{uuid4().hex[:6]}"
            repo_dir, work_branch, base_branch = clone_repo(repo, folder, work_branch)
            summary = run_agent(repo_dir, task_text, job_id)
            diff = stage_changes(repo_dir)
            if not diff:
                raise AIError("AI made no changes")
            pr_text = write_pr_text(task_text, diff, summary)
            commit_and_push(repo_dir, work_branch, pr_text.get("commit_message"))
            pr_url = open_pull_request(
                repo,
                work_branch,
                base_branch,
                pr_text.get("pr_title"),
                pr_text.get("pr_body"),
            )
            logger.info("Job %s: PR opened %s", job_id, pr_url)

        save_result(
            job_id, status=JobStatus.COMPLETED, engine="opencode", pr_url=pr_url
        )
        message = f"✅ PR ready: <{pr_url}|View pull request>"
    except Exception as e:
        logger.exception("Job %s Failed", job_id)
        save_result(job_id, status=JobStatus.FAILED, error=str(e))
        message = f"❌ Failed : {str(e).splitlines()[0][:200]}"

    post_message(reply_to["channel"], reply_to["thread_ts"], message)
