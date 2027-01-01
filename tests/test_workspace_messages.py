"""Step 4: a Slack message uses the settings of its own workspace. Slack is faked."""

import asyncio
import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from prforge import worker
from prforge.adapters.slack import create_task
from prforge.database import get_session
from prforge.main import app
from prforge.models import (
    ChannelRepository,
    GithubConnection,
    Job,
    SlackInstallation,
)
from prforge.routes import slack as slack_route
from prforge.schemas.slack import SlackEventCallback
from prforge.services import workspaces
from prforge.services.crypto import encrypt
from prforge.services.slack_client import post_message, post_message_async

# Skipped until check_access exists in services/workspaces.py
if not hasattr(workspaces, "check_access"):
    pytest.skip("step 4 is not written yet", allow_module_level=True)


def make_event(team_id="T_ENV", user="U_ALLOWED", channel="C_LINKED"):
    return {
        "type": "event_callback",
        "event_id": f"test-{uuid4()}",
        "team_id": team_id,
        "event": {
            "type": "app_mention",
            "user": user,
            "text": "<@UBOT> fix the login bug",
            "channel": channel,
            "ts": "100.1",
        },
    }


def send(payload):
    body = json.dumps(payload).encode()
    timestamp = str(int(time.time()))
    digest = hmac.new(
        b"test-signing-secret", f"v0:{timestamp}:".encode() + body, hashlib.sha256
    ).hexdigest()
    headers = {
        "X-Slack-Request-Timestamp": timestamp,
        "X-Slack-Signature": f"v0={digest}",
    }
    response = TestClient(app).post("/webhooks/slack", content=body, headers=headers)
    assert response.status_code == 200


@pytest.fixture
def slack(monkeypatch):
    """Every message sent to Slack lands in this list as (token, channel, text)."""
    sent = []

    def answer(request):
        body = json.loads(request.content)
        token = request.headers["Authorization"].removeprefix("Bearer ")
        sent.append((token, body["channel"], body["text"]))
        return httpx.Response(200, json={"ok": True})

    def handle(self, request):
        request.read()
        return answer(request)

    async def handle_async(self, request):
        await request.aread()
        return answer(request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle_async)
    return sent


# These need no database


def test_task_keeps_the_team():
    payload = SlackEventCallback.model_validate(make_event("T1"))
    task = create_task(payload, "team/repo", "T1", 99)
    assert (task.repo, task.team_id, task.github_installation_id) == (
        "team/repo",
        "T1",
        99,
    )


def test_replies_use_the_token_they_are_given(slack):
    asyncio.run(post_message_async("C1", "1.1", "on it", token="xoxb-team"))
    post_message("C1", "1.1", "done", token="xoxb-team")
    assert [token for token, _, _ in slack] == ["xoxb-team", "xoxb-team"]


def test_replies_use_the_env_token_when_none_is_given(slack):
    post_message("C1", "1.1", "done")
    assert slack == [("test-bot-token", "C1", "done")]


# These need a real PostgreSQL database: set TEST_DATABASE_URL to run them


@pytest.fixture
def team(session, slack, monkeypatch):
    """An approved workspace: U_TEAM may start jobs, C_TEAM is linked to team/repo."""
    queue = Mock()
    monkeypatch.setattr(slack_route, "task_queue", queue)
    app.dependency_overrides[get_session] = lambda: session

    workspace = SlackInstallation(
        team_id=f"T{uuid4().hex[:10]}",
        team_name="Team",
        bot_token=encrypt("xoxb-team"),
        installed_by="U_TEAM",
        approved=True,
        allowed_users=["U_TEAM"],
    )
    session.add(workspace)
    session.flush()
    github = GithubConnection(
        workspace_id=workspace.id, installation_id=99, account="team", repos=[]
    )
    session.add(github)
    session.flush()
    session.add(
        ChannelRepository(
            workspace_id=workspace.id,
            github_connection_id=github.id,
            channel_id="C_TEAM",
            channel_name="dev",
            repo="team/repo",
        )
    )
    session.commit()
    team_id = workspace.team_id

    yield SimpleNamespace(id=team_id, workspace=workspace, queue=queue)

    app.dependency_overrides.clear()
    session.rollback()
    session.execute(delete(Job).where(Job.event_id.like("test-%")))
    session.execute(
        delete(SlackInstallation).where(SlackInstallation.team_id == team_id)
    )
    session.commit()


def jobs(session, team_id):
    session.expire_all()
    return session.scalars(select(Job).where(Job.team_id == team_id)).all()


def test_message_uses_its_own_workspace(team, session, slack):
    send(make_event(team.id, "U_TEAM", "C_TEAM"))
    [job] = jobs(session, team.id)
    assert (job.repo, job.github_installation_id) == ("team/repo", 99)
    team.queue.enqueue.assert_called_once()
    [(token, channel, _)] = slack
    assert (token, channel) == ("xoxb-team", "C_TEAM")


@pytest.mark.parametrize(
    ("user", "channel", "approved"),
    [
        ("U_TEAM", "C_TEAM", False),
        ("U_STRANGER", "C_TEAM", True),
        ("U_TEAM", "C_OTHER", True),
        # Allowed in .env, but that list is not for this workspace
        ("U_ALLOWED", "C_LINKED", True),
    ],
    ids=["not approved", "user not allowed", "channel not linked", "only in .env"],
)
def test_refused_message_gets_a_reason_but_no_job(
    team, session, slack, user, channel, approved
):
    team.workspace.approved = approved
    session.commit()
    send(make_event(team.id, user, channel))
    assert jobs(session, team.id) == []
    team.queue.enqueue.assert_not_called()
    [(token, sent_to, text)] = slack
    assert (token, sent_to) == ("xoxb-team", channel)
    assert text


def test_uninstalled_workspace_gets_no_reply_and_no_job(team, session, slack):
    team.workspace.bot_token = None
    session.commit()
    send(make_event(team.id, "U_TEAM", "C_TEAM"))
    assert jobs(session, team.id) == []
    team.queue.enqueue.assert_not_called()
    assert slack == []


def test_team_without_a_row_still_uses_env(team, session, slack):
    event = make_event("T_NOT_SAVED")
    send(event)
    session.expire_all()
    job = session.scalar(select(Job).where(Job.event_id == event["event_id"]))
    assert (job.repo, job.team_id) == ("owner/repo", None)
    assert slack[0][0] == "test-bot-token"


@pytest.mark.parametrize("uninstalled", [False, True])
def test_worker_answers_with_the_team_token(
    team, session, slack, monkeypatch, uninstalled
):
    send(make_event(team.id, "U_TEAM", "C_TEAM"))
    [job] = jobs(session, team.id)
    if uninstalled:
        team.workspace.bot_token = None
    session.commit()
    slack.clear()
    # Stops the job at its first step: no GitHub, no AI
    monkeypatch.setattr(worker, "clone_repo", Mock(side_effect=RuntimeError("stop")))
    worker.run_job(job.id)
    # No token: no reply, and never the one from .env
    expected = [] if uninstalled else [("xoxb-team", "C_TEAM")]
    assert [(token, channel) for token, channel, _ in slack] == expected
