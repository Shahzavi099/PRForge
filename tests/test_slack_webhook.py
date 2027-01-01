import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from prforge.database import get_session
from prforge.main import app
from prforge.routes import slack as slack_route

URL = "/webhooks/slack"


def make_event(user="U_ALLOWED", **event):
    return {
        "type": "event_callback",
        "event_id": "Ev1",
        "team_id": "T1",
        "event": {
            "type": "app_mention",
            "user": user,
            "text": "<@UBOT> fix the login bug",
            "channel": "C_LINKED",
            "ts": "100.1",
            **event,
        },
    }


def send(client, payload, secret="test-signing-secret", age=0):
    """Send a request signed the same way Slack signs it."""
    body = json.dumps(payload).encode()
    timestamp = str(int(time.time()) - age)
    digest = hmac.new(
        secret.encode(), f"v0:{timestamp}:".encode() + body, hashlib.sha256
    ).hexdigest()
    return client.post(
        URL,
        content=body,
        headers={
            "X-Slack-Request-Timestamp": timestamp,
            "X-Slack-Signature": f"v0={digest}",
        },
    )


@pytest.fixture
def fakes(monkeypatch):
    """Replace the database, Slack and Redis with fakes."""
    fakes = SimpleNamespace(
        create_job=Mock(return_value=SimpleNamespace(id=7)),
        reply=AsyncMock(return_value=True),
        queue=Mock(),
    )
    monkeypatch.setattr(slack_route, "create_job", fakes.create_job)
    monkeypatch.setattr(slack_route, "post_message_async", fakes.reply, raising=False)
    monkeypatch.setattr(slack_route, "task_queue", fakes.queue)
    # No saved workspace: these tests use the settings from .env
    monkeypatch.setattr(slack_route, "find_workspace", lambda *_: None, raising=False)
    return fakes


@pytest.fixture
def client(fakes):
    app.dependency_overrides[get_session] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_url_verification_returns_the_challenge(client):
    payload = {"type": "url_verification", "challenge": "abc", "token": "t"}
    response = send(client, payload)
    assert response.status_code == 200
    assert response.json() == {"challenge": "abc"}


def test_missing_headers_are_rejected(client, fakes):
    assert client.post(URL, json=make_event()).status_code == 401
    fakes.create_job.assert_not_called()


def test_wrong_signature_is_rejected(client, fakes):
    assert send(client, make_event(), secret="wrong-secret").status_code == 401
    fakes.create_job.assert_not_called()


def test_old_request_is_rejected(client, fakes):
    # The signature is correct, so only the age can cause the 401
    assert send(client, make_event(), age=60 * 6).status_code == 401
    fakes.create_job.assert_not_called()


def test_valid_mention_replies_and_queues_the_job(client, fakes):
    assert send(client, make_event()).status_code == 200
    task = fakes.create_job.call_args.args[0]
    assert (task.text, task.repo) == ("fix the login bug", "owner/repo")
    fakes.reply.assert_awaited_once()
    fakes.queue.enqueue.assert_called_once()
    assert fakes.queue.enqueue.call_args.args == (slack_route.run_job, 7)


@pytest.mark.parametrize(
    "event",
    [
        make_event(user="U_STRANGER"),
        make_event(bot_id="B1"),
        make_event(channel="C_UNKNOWN"),
    ],
    ids=["user not on allowlist", "message from a bot", "channel without a repo"],
)
def test_ignored_messages_do_not_create_a_job(client, fakes, event):
    assert send(client, event).status_code == 200
    fakes.create_job.assert_not_called()
    fakes.queue.enqueue.assert_not_called()


def test_duplicate_event_is_not_queued_again(client, fakes):
    fakes.create_job.return_value = None  # what create_job returns for a duplicate
    assert send(client, make_event()).status_code == 200
    fakes.reply.assert_not_awaited()
    fakes.queue.enqueue.assert_not_called()
