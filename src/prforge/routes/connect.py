import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from prforge.database import get_session
from prforge.exceptions import SlackError
from prforge.providers.slack import exchange_code, get_install_url
from prforge.services.workspaces import save_workspace

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/slack/install")
def slack_install(request: Request):
    state = secrets.token_urlsafe(32)
    request.session["slack_install_state"] = state
    return RedirectResponse(get_install_url(state))


@router.get("/slack/oauth/callback")
def slack_oauth_callback(
    request: Request,
    db: Annotated[Session, Depends(get_session)],
    code: str | None = None,
    state: str | None = None,
):
    # pop: the state works only once
    expected_state = request.session.pop("slack_install_state", None)
    if not expected_state or not state or not code:
        raise HTTPException(400, "Slack install failed. Try again.")
    if not secrets.compare_digest(expected_state.encode(), state.encode()):
        raise HTTPException(400, "Slack install failed. Try again.")
    try:
        response = exchange_code(code)
        team = response.get("team")
        if not team:
            raise HTTPException(400, "Slack install failed. Try again.")
        save_workspace(
            db,
            team["id"],
            team["name"],
            response["access_token"],
            response["authed_user"]["id"],
        )
    except SlackError as e:
        logger.warning("%s", e)
        raise HTTPException(400, "Slack install failed. Try again.") from e

    return {"message": "PRForge is installed"}
