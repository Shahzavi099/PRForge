from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from prforge.models import SlackInstallation
from prforge.models.channel_repository import ChannelRepository
from prforge.models.github import GithubConnection
from prforge.services.crypto import decrypt, encrypt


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


@dataclass
class Access:
    repo: str | None = None
    installation_id: int | None = None
    problem: str | None = None


def get_bot_token(workspace: SlackInstallation) -> str | None:
    if not workspace.bot_token:
        return None
    return decrypt(workspace.bot_token)


def check_access(
    session: Session, workspace: SlackInstallation, channel_id: str, user_id: str
) -> Access:
    access = Access()
    if not workspace.approved:
        access.problem = "Workspace not approved"
        return access
    row = session.execute(
        select(ChannelRepository.repo, GithubConnection.installation_id)
        .join(
            GithubConnection,
            GithubConnection.id == ChannelRepository.github_connection_id,
        )
        .where(
            ChannelRepository.channel_id == channel_id,
            ChannelRepository.workspace_id == workspace.id,
        )
    ).first()
    if not row:
        return Access(problem="Channel not linked to a repository")
    if user_id not in workspace.allowed_users:
        access.problem = "User not allowed"
        return access
    return Access(repo=workspace.repo, installation_id=workspace.github_installation_id)
