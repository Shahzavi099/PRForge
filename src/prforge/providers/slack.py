import logging
from urllib.parse import urlencode

import httpx

from prforge.config.settings import settings
from prforge.exceptions import SlackError

OAUTH_SCOPE = "app_mentions:read,chat:write,channels:read,groups:read,users:read"

logger = logging.getLogger(__name__)


def get_install_url(state: str) -> str:
    base_url = "https://slack.com/oauth/v2/authorize"
    params = {
        "client_id": settings.slack_client_id,
        "state": state,
        "scope": OAUTH_SCOPE,
        "redirect_uri": settings.app_base_url + "/slack/oauth/callback",
    }
    return f"{base_url}?{urlencode(params)}"


def exchange_code(code: str) -> dict:
    """Swap the code from the callback URL for Slack's answer with the bot token."""
    try:
        response = httpx.post(
            url="https://slack.com/api/oauth.v2.access",
            data={
                "client_id": settings.slack_client_id,
                "client_secret": settings.slack_client_secret,
                "code": code,
                "redirect_uri": settings.app_base_url + "/slack/oauth/callback",
            },
        )
    except httpx.HTTPError as e:
        logger.exception("Slack install failed")
        raise SlackError("Slack did not answer") from e
    return _read_answer(response)


def _read_answer(response: httpx.Response) -> dict:
    # Slack answers HTTP 200 even on errors, so the real result is in "ok"
    try:
        data = response.json()
    except ValueError as e:
        raise SlackError(
            f"Slack install failed: not JSON (HTTP {response.status_code})"
        ) from e
    if not data.get("ok"):
        raise SlackError(f"Slack install failed: {data.get('error')}")
    return data
