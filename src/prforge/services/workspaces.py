from sqlalchemy import select
from sqlalchemy.orm import Session

from prforge.models import SlackInstallation
from prforge.services.crypto import encrypt


def find_workspace(session: Session, team_id: str) -> SlackInstallation | None:
    query = select(SlackInstallation).where(SlackInstallation.team_id == team_id)
    return session.scalar(query)


def save_workspace(
    session: Session, team_id: str, team_name: str, bot_token: str, user_id: str
) -> SlackInstallation:
    workspace = find_workspace(session, team_id)
    if not workspace:
        workspace = SlackInstallation(team_id=team_id, allowed_users=[user_id])
        session.add(workspace)
    # A second install keeps `approved` and `allowed_users`
    workspace.team_name = team_name
    workspace.bot_token = encrypt(bot_token)
    workspace.installed_by = user_id
    session.commit()
    return workspace
