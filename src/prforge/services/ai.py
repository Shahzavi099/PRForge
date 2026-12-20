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
    if not settings.coder_models:
        raise AIError("CODER_MODELS is empty")
    prompt = _build_prompt(task)
    last_error = None
    # Try each model in CODER_MODELS in order; the first one that works wins.
    for model in settings.coder_models:
        try:
            return _run_opencode(repo_dir, prompt, model, job_id)
        except AIError as e:
            logger.warning("Coder model %s failed (%s), trying the next one", model, e)
            last_error = e
    raise last_error


# Rules for the coding agent. Works for any task: bug fix, new feature (e.g. a button), docs, refactor.
AGENT_RULES = """You are working inside a git repository. Do the task below.
Rules:
- The task can be a bug fix, a new feature (for example a new button or page), a docs change or a refactor.
- Do only what the task asks. Keep changes small and focused.
- Follow the project's existing style, structure and naming.
- Do NOT run git commit or git push.
- End with a short summary of what you changed."""

# Rules for the PR text model. The commit type comes from the change, so a feature is not called a "fix".
PR_TEXT_RULES = """You write the commit message and pull request text for a code change.
Reply with JSON only, with exactly these keys: commit_message, pr_title, pr_body.
- commit_message: Conventional Commits style "<type>: <short summary>", all lowercase, max 72 characters.
  Pick the type from what the diff really does:
  feat = new feature or new UI (button, page, endpoint)
  fix = bug fix
  docs = documentation only
  style = formatting only, no logic change
  refactor = code change that adds no feature and fixes no bug
  test = tests only
  chore = config, dependencies, build
- pr_title: the same as commit_message.
- pr_body: markdown with two sections: "## Summary" (1-2 sentences on what and why) and "## Changes" (a bullet list of files and what changed)."""


def _build_prompt(task: str) -> str:
    return f"{AGENT_RULES}\n\nTask: {task}"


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
            # key only via env, never written into repo_dir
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
                "content": PR_TEXT_RULES,
            },
            {
                "role": "user",
                "content": f"Task: {task} \nDiff: {diff[:6000]}\nSummary: {summary}",
            },
        ]
        # PR_TEXT_MODELS: OpenRouter tries these in order by itself ("models" list)
        models = settings.pr_text_models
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
