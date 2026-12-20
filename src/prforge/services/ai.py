import json
import logging
import os
import subprocess
from pathlib import Path

import httpx

from prforge.config import settings
from prforge.exceptions import AIError

# seconds; free models can be slow, but a stuck agent can't block the worker forever
AI_TIMEOUT = 600
logger = logging.getLogger(__name__)


def run_agent(repo_dir: Path, task: str, job_id: int) -> str:
    if not settings.openrouter_api_key:
        raise AIError("Open Router API Key is missing")
    prompt = _build_prompt(task)
    try:
        result = _run_opencode(repo_dir, prompt, settings.coder_model, job_id)
    except AIError as e:
        logger.warning("Coder model failed (%s), trying backup", e)
        result = _run_opencode(repo_dir, prompt, settings.backup_model, job_id)
    return result


def _build_prompt(task: str) -> str:
    return f"Rules: Fix only what the task asks.\nKeep changes small.\nDo NOT run git commit or git push.\nEnd with a short summary of what you changed.\n\nTask: {task}"


def _run_opencode(repo_dir: Path, prompt: str, model: str, job_id: int) -> str:
    try:
        result = subprocess.run(
            [
                "opencode",
                "run",
                "--model",
                model,
                "--auto",
                "--dir",
                str(repo_dir),
                "--title",
                f"PRForge job {job_id}",
                prompt,
            ],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            check=True,
            timeout=AI_TIMEOUT,
            env={**os.environ, "OPENROUTER_API_KEY": settings.openrouter_api_key},
        )
    except FileNotFoundError:
        raise AIError("opencode not installed / not in PATH") from None
    except subprocess.CalledProcessError as e:
        raise AIError(f"AI failed: {e.stderr[-300:].strip()}") from None
    except subprocess.TimeoutExpired:
        raise AIError(f"AI timed out after {AI_TIMEOUT}s") from None
    return result.stdout.strip()


def write_pr_text(task: str, diff: str, summary: str) -> dict:
    with httpx.Client() as client:
        messages = [
            {
                "role": "system",
                "content": "You write git commit messages. Reply with JSON only. with keys commit_message, pr_title and pr_body.",
            },
            {
                "role": "user",
                "content": f"Task: {task} \nDiff: {diff[:6000]}\nSummary: {summary}",
            },
        ]
        models = [settings.pr_text_model, settings.backup_small_model]
        try:
            response = client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
                json={
                    "models": models,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                },
                timeout=60,
            )
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
            text = text[text.find("{") : text.rfind("}") + 1]
            pr_text = json.loads(text)
            if (
                not pr_text.get("commit_message")
                or not pr_text.get("pr_title")
                or not pr_text.get("pr_body")
            ):
                raise AIError(
                    "AI couldnt generate the pr title, pr body or commit message"
                )

        except Exception as e:
            logger.warning("PR text failed (%s), using static text", e)
            pr_text = {
                "commit_message": f"PRForge: {task}",
                "pr_title": f"PRForge: {task}",
                "pr_body": summary,
            }
        return pr_text
