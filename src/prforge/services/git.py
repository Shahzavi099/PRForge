import logging
import os
import subprocess
from pathlib import Path

from prforge.config import settings
from prforge.exceptions import GitError
from prforge.providers import github

logger = logging.getLogger(__name__)

# seconds; a stuck clone can't block the worker forever
GIT_TIMEOUT = 300


def _hide_token(text: str) -> str:
    token = settings.github_token
    return text.replace(token, "***") if token else text


def _run(args: list[str], cwd: Path | None = None, auth: bool = False) -> str:
    # args without "git", e.g. ["clone", ...]; args[0] is the git command name
    cmd = ["git"]
    if auth and settings.github_token:
        # token goes in a header for this one command, never saved in .git/config
        cmd += ["-c", f"http.extraHeader={github.auth_header()}"]
    cmd += args
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
            timeout=GIT_TIMEOUT,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except subprocess.CalledProcessError as e:
        raise GitError(
            _hide_token(f"git {args[0]} failed: {e.stderr.strip()}")
        ) from None
    except subprocess.TimeoutExpired:
        raise GitError(f"git {args[0]} timed out after {GIT_TIMEOUT}s") from None
    return result.stdout.strip()


def clone_repo(repo: str, folder: str, work_branch: str) -> tuple[Path, str, str]:
    # plain URL, no token in it; login is added by _run(auth=True)
    url = github.clone_url(repo)

    repo_dir = Path(folder) / "repo"

    # no --branch: always clone the repo's default branch
    _run(["clone", "--depth", "1", "--", url, str(repo_dir)], auth=True)
    base_branch = _run(["branch", "--show-current"], cwd=repo_dir)
    base = base_branch.replace("/", "-")
    work_branch = work_branch + "-from-" + base
    _run(["checkout", "-b", work_branch], cwd=repo_dir)
    _run(["config", "user.name", settings.git_author_name], cwd=repo_dir)
    _run(["config", "user.email", settings.git_author_email], cwd=repo_dir)
    logger.info(
        "Cloned %s (base=%s) into %s on %s",
        repo,
        base_branch,
        repo_dir,
        work_branch,
    )
    return repo_dir, work_branch, base_branch


def commit_and_push(repo_dir, branch, message):
    _run(["commit", "-m", message], cwd=repo_dir)
    _run(["push", "-u", "origin", branch], cwd=repo_dir, auth=True)


def stage_changes(repo_dir) -> str:
    _run(["add", "-A"], cwd=repo_dir)
    return _run(["diff", "--cached"], cwd=repo_dir)
