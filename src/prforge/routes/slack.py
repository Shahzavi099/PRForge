import hashlib
import hmac
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from prforge.adapters.slack import create_task
from prforge.config import settings
from prforge.database import get_session
from prforge.schemas.slack import SlackEventCallback, SlackPayload, SlackUrlVerification
from prforge.services.jobs import create_job
from prforge.services.slack_client import post_slack_reply
from prforge.task_queue import task_queue
from prforge.worker import run_job

router = APIRouter()

# Made once: turns raw Slack data into the right model (SlackPayload is an alias, so it needs a TypeAdapter)
SLACK_ADAPTER = TypeAdapter(SlackPayload)


@router.post("/webhooks/slack")
async def slack_events(
    request: Request, session: Annotated[Session, Depends(get_session)]
):
    # Read the two headers Slack sends for the signature check
    slack_timestamp = request.headers.get("X-Slack-Request-Timestamp")
    slack_signature = request.headers.get("X-Slack-Signature")

    # No headers → not from Slack
    if not slack_timestamp or not slack_signature:
        raise HTTPException(status_code=401, detail="Missing Slack headers.")

    # No secret in .env → we can't check the signature, so reject
    if not settings.slack_signing_secret:
        raise HTTPException(status_code=401, detail="Slack is not configured.")

    # The timestamp must be a number (a bad header would crash int())
    if not slack_timestamp.isdigit():
        raise HTTPException(status_code=401, detail="Invalid Slack timestamp.")

    # Reject requests older than 5 minutes (stops replays)
    if abs(time.time() - int(slack_timestamp)) > 60 * 5:
        raise HTTPException(status_code=401, detail="Request timestamp is too old.")

    # Read the raw bytes (the signature is made from these exact bytes)
    body = await request.body()

    # Build "v0:<timestamp>:<body>", sign it with our secret, put "v0=" in front
    base_string = f"v0:{slack_timestamp}:".encode() + body
    expected_signature = (
        "v0="
        + hmac.new(
            settings.slack_signing_secret.encode(),
            base_string,
            hashlib.sha256,
        ).hexdigest()
    )

    # Compare safely (same time for any input); no match → 401
    if not hmac.compare_digest(expected_signature, slack_signature):
        raise HTTPException(status_code=401, detail="Invalid signature.")

    # Turn the JSON bytes into a Slack model; bad data → 400
    try:
        payload = SLACK_ADAPTER.validate_json(body)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=e.errors())

    # Slack's one-time URL check: send the challenge back
    if isinstance(payload, SlackUrlVerification):
        return {"challenge": payload.challenge}

    if isinstance(payload, SlackEventCallback):
        if (
            payload.event.bot_id
            or payload.event.user not in settings.allowed_slack_users
        ):
            return {"status": "ok"}
        task = create_task(payload)
        if not task:
            return {"status": "ok"}
        job = create_job(task, session)
        if not job:
            return {"status": "ok"}

        await post_slack_reply(task)
        task_queue.enqueue(
            run_job, job.id, job_id=f"prforge-job-{job.id}", job_timeout="30m"
        )

    return {"status": "ok"}
