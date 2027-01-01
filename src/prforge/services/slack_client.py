import logging

import httpx

from prforge.config import settings

logger = logging.getLogger(__name__)

SLACK_POST_URL = "https://slack.com/api/chat.postMessage"
SLACK_TIMEOUT = 10  # seconds


# --- shared helpers (used by the async and the sync sender) ---


def _headers(token: str | None) -> dict[str, str]:
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {"Authorization": f"Bearer {settings.slack_bot_token}"}


def _payload(channel: str, thread_ts: str, text: str) -> dict[str, str]:
    return {"channel": channel, "thread_ts": thread_ts, "text": text}


def _is_ok(response: httpx.Response) -> bool:
    # Slack answers HTTP 200 even on errors, so the real result is in "ok"
    try:
        data = response.json()
    except ValueError:
        logger.warning("Slack reply failed: not JSON (HTTP %s)", response.status_code)
        return False
    if not data.get("ok"):
        logger.warning("Slack reply failed: %s", data.get("error"))
        return False
    return True


# --- senders ---


def post_message(
    channel: str, thread_ts: str, text: str, token: str | None = None
) -> bool:
    """Sync: for the RQ worker (plain def). Never raises."""
    payload = _payload(channel, thread_ts, text)
    try:
        with httpx.Client(timeout=SLACK_TIMEOUT) as client:
            response = client.post(
                SLACK_POST_URL, headers=_headers(token), json=payload
            )
    except httpx.HTTPError:
        logger.exception("Slack reply failed")
        return False
    return _is_ok(response)


async def post_message_async(
    channel: str, thread_ts: str, text: str, token: str | None = None
) -> bool:
    """Async: for FastAPI routes (async def)."""
    payload = _payload(channel, thread_ts, text)
    try:
        async with httpx.AsyncClient(timeout=SLACK_TIMEOUT) as client:
            response = await client.post(
                SLACK_POST_URL, headers=_headers(token), json=payload
            )
    except httpx.HTTPError:
        logger.exception("Slack reply failed")
        return False
    return _is_ok(response)
