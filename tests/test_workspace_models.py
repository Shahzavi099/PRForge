"""Step 2: the tables for many workspaces."""

from uuid import uuid4

import pytest
from alembic import command
from conftest import alembic_config
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from prforge import models
from prforge.database import Base

if not hasattr(models, "SlackInstallation"):
    pytest.skip("the workspace models do not exist yet", allow_module_level=True)

TABLES = Base.metadata.tables


def make_workspace(**values):
    return models.SlackInstallation(
        **{
            "team_id": f"T{uuid4().hex[:10]}",
            "team_name": "Test team",
            "bot_token": "encrypted",
            "installed_by": "U1",
            **values,
        }
    )


# These need no database


@pytest.mark.parametrize(
    ("table", "columns"),
    [
        (
            "slack_installations",
            "id team_id team_name bot_token installed_by approved allowed_users created_at",
        ),
        ("github_connections", "id workspace_id installation_id account repos"),
        (
            "channel_repositories",
            "id workspace_id github_connection_id channel_id channel_name repo",
        ),
    ],
)
def test_table_has_its_columns(table, columns):
    assert set(columns.split()) <= set(TABLES[table].columns.keys())


@pytest.mark.parametrize(
    "column",
    ["slack_installations.bot_token", "jobs.team_id", "jobs.github_installation_id"],
)
def test_column_can_be_empty(column):
    table, name = column.split(".")
    assert TABLES[table].columns[name].nullable


# These need a real PostgreSQL database: set TEST_DATABASE_URL to run them


def test_migration_matches_the_models(session):
    command.check(alembic_config())


def test_new_workspace_is_not_approved(session):
    workspace = make_workspace()
    session.add(workspace)
    session.flush()
    assert workspace.approved is False
    assert workspace.allowed_users == []
    session.rollback()


def test_same_team_cannot_be_saved_twice(session):
    session.add(make_workspace(team_id="T_SAME"))
    session.flush()
    session.add(make_workspace(team_id="T_SAME"))
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_deleting_a_workspace_deletes_its_links(session):
    workspace = make_workspace()
    session.add(workspace)
    session.flush()
    connection = models.GithubConnection(
        workspace_id=workspace.id,
        installation_id=5_000_000_000,  # too big for a normal integer
        account="owner",
        repos=["owner/repo"],
    )
    session.add(connection)
    session.flush()
    link = {
        "workspace_id": workspace.id,
        "github_connection_id": connection.id,
        "channel_id": "C1",
        "channel_name": "general",
        "repo": "owner/repo",
    }
    session.add(models.ChannelRepository(**link))
    session.flush()

    # One channel can have only one repo
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(models.ChannelRepository(**link))
        session.flush()

    workspace_id = workspace.id
    session.expire_all()
    session.delete(workspace)
    session.flush()
    for model in (models.GithubConnection, models.ChannelRepository):
        count = select(func.count()).where(model.workspace_id == workspace_id)
        assert session.scalar(count) == 0
    session.rollback()
