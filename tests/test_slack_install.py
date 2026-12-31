"""Step 3: "Add to Slack". Slack itself is faked, so nothing is really installed."""

from types import SimpleNamespace
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

# Skipped until src/prforge/routes/connect.py exists
pytest.importorskip("prforge.routes.connect")

from prforge.database import get_session
from prforge.main import app
from prforge.models import SlackInstallation
from prforge.services.crypto import decrypt

CALLBACK = "/slack/oauth/callback"


@pytest.fixture
def slack(monkeypatch):
    """Answers instead of Slack. Change `answer` to test another reply."""

    fake = SimpleNamespace(
        requests=[],
        answer={
            "ok": True,
            "access_token": "xoxb-secret",
            "team": {"id": "T_NEW", "name": "New team"},
            "authed_user": {"id": "U_ADMIN"},
        },
    )

    def handle(self, request):
        request.read()
        fake.requests.append(request)
        return httpx.Response(200, json=fake.answer)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    return fake


@pytest.fixture
def no_database():
    fake_session = Mock()
    app.dependency_overrides[get_session] = lambda: fake_session
    yield fake_session
    app.dependency_overrides.clear()


@pytest.fixture
def database(session):
    app.dependency_overrides[get_session] = lambda: session
    yield session
    app.dependency_overrides.clear()
    session.rollback()
    session.execute(
        delete(SlackInstallation).where(SlackInstallation.team_id == "T_NEW")
    )
    session.commit()


def start(client):
    """Opens the install link and returns what we sent to Slack."""
    response = client.get("/slack/install", follow_redirects=False)
    assert response.is_redirect
    url = urlparse(response.headers["location"])
    return url, {key: value[0] for key, value in parse_qs(url.query).items()}


def finish(client, state, code="the-code"):
    return client.get(
        CALLBACK, params={"code": code, "state": state}, follow_redirects=False
    )


# These need no database


def test_install_link_goes_to_slack():
    url, query = start(TestClient(app))
    assert f"{url.netloc}{url.path}" == "slack.com/oauth/v2/authorize"
    assert query["client_id"] == "slack-id"
    assert query["redirect_uri"] == f"http://testserver{CALLBACK}"
    assert {"app_mentions:read", "chat:write"} <= set(query["scope"].split(","))
    assert len(query["state"]) >= 32


def test_state_is_new_every_time():
    client = TestClient(app)
    assert start(client)[1]["state"] != start(client)[1]["state"]


def test_wrong_state_is_rejected(slack, no_database):
    client = TestClient(app)
    start(client)
    assert finish(client, "wrong").status_code == 400
    assert slack.requests == []
    no_database.commit.assert_not_called()


def test_state_from_another_browser_is_rejected(slack, no_database):
    state = start(TestClient(app))[1]["state"]
    assert finish(TestClient(app), state).status_code == 400
    assert slack.requests == []


def test_cancelled_install_is_rejected(slack, no_database):
    client = TestClient(app)
    state = start(client)[1]["state"]
    response = client.get(CALLBACK, params={"error": "access_denied", "state": state})
    assert response.status_code == 400
    assert slack.requests == []


@pytest.mark.parametrize(
    "answer",
    [
        {"ok": False, "error": "invalid_code"},
        # Installed for a whole organization: there is no team
        {
            "ok": True,
            "access_token": "xoxb-secret",
            "team": None,
            "authed_user": {"id": "U_ADMIN"},
        },
    ],
)
def test_bad_answer_from_slack_is_rejected(slack, no_database, answer):
    slack.answer = answer
    client = TestClient(app)
    response = finish(client, start(client)[1]["state"])
    assert response.status_code == 400
    no_database.commit.assert_not_called()


# These need a real PostgreSQL database: set TEST_DATABASE_URL to run them


def saved(session):
    session.expire_all()
    query = select(SlackInstallation).where(SlackInstallation.team_id == "T_NEW")
    return session.scalars(query).all()


def test_install_is_saved(slack, database):
    client = TestClient(app)
    response = finish(client, start(client)[1]["state"])
    assert response.status_code < 400
    assert "xoxb-secret" not in response.text

    sent = parse_qs(slack.requests[0].content.decode())
    assert slack.requests[0].url == "https://slack.com/api/oauth.v2.access"
    assert sent["code"] == ["the-code"]
    assert sent["client_secret"] == ["slack-secret"]
    assert sent["redirect_uri"] == [f"http://testserver{CALLBACK}"]

    [workspace] = saved(database)
    assert workspace.team_name == "New team"
    assert workspace.installed_by == "U_ADMIN"
    assert workspace.allowed_users == ["U_ADMIN"]
    assert workspace.approved is False
    assert workspace.bot_token != "xoxb-secret"
    assert decrypt(workspace.bot_token) == "xoxb-secret"


def test_state_works_only_once(slack, database):
    client = TestClient(app)
    state = start(client)[1]["state"]
    assert finish(client, state).status_code < 400
    assert finish(client, state).status_code == 400


def test_second_install_keeps_the_settings(slack, database):
    client = TestClient(app)
    finish(client, start(client)[1]["state"])
    [workspace] = saved(database)
    workspace.approved = True
    workspace.allowed_users = ["U_ADMIN", "U_FRIEND"]
    database.commit()

    slack.answer = {**slack.answer, "access_token": "xoxb-new"}
    finish(client, start(client)[1]["state"])
    [workspace] = saved(database)
    assert decrypt(workspace.bot_token) == "xoxb-new"
    assert workspace.approved is True
    assert workspace.allowed_users == ["U_ADMIN", "U_FRIEND"]
