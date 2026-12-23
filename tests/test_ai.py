import json

import httpx
import pytest

from prforge.exceptions import AIError
from prforge.services import ai


def fake_opencode(monkeypatch, failing):
    """Replace OpenCode. Models in `failing` raise an error. Returns the models tried."""
    tried = []

    def run(repo_dir, prompt, model, job_id):
        tried.append(model)
        if model in failing:
            raise AIError(f"{model} failed")
        return f"done by {model}"

    monkeypatch.setattr(ai, "_run_opencode", run)
    return tried


def fake_openrouter(monkeypatch, status, content=""):
    """Replace the OpenRouter API with a fixed answer."""
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            status, json={"choices": [{"message": {"content": content}}]}
        )
    )
    client = httpx.Client(transport=transport)
    monkeypatch.setattr(ai.httpx, "Client", lambda: client)


def test_first_working_model_is_used(monkeypatch, tmp_path):
    tried = fake_opencode(monkeypatch, failing=[])
    assert ai.run_agent(tmp_path, "task", 1) == "done by model-a"
    assert tried == ["model-a"]


def test_next_model_is_tried_when_one_fails(monkeypatch, tmp_path):
    tried = fake_opencode(monkeypatch, failing=["model-a"])
    assert ai.run_agent(tmp_path, "task", 1) == "done by model-b"
    assert tried == ["model-a", "model-b"]


def test_error_when_every_model_fails(monkeypatch, tmp_path):
    fake_opencode(monkeypatch, failing=["model-a", "model-b"])
    with pytest.raises(AIError, match="model-b failed"):
        ai.run_agent(tmp_path, "task", 1)


def test_pr_text_comes_from_the_model(monkeypatch):
    text = {"commit_message": "fix: bug", "pr_title": "fix: bug", "pr_body": "Body"}
    fake_openrouter(monkeypatch, 200, json.dumps(text))
    assert ai.write_pr_text("task", "diff", "summary") == text


@pytest.mark.parametrize(
    ("status", "content"),
    [(500, ""), (200, "not json"), (200, '{"pr_title": "only a title"}')],
    ids=["API error", "not JSON", "missing keys"],
)
def test_simple_pr_text_is_used_when_the_model_fails(monkeypatch, status, content):
    fake_openrouter(monkeypatch, status, content)
    assert ai.write_pr_text("add a button", "diff", "summary") == {
        "commit_message": "PRForge: add a button",
        "pr_title": "PRForge: add a button",
        "pr_body": "summary",
    }
