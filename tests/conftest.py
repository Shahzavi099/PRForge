"""Test settings. They are set before prforge is imported, so tests never use real keys."""

import base64
import os
from pathlib import Path

import pytest

# Only a database given on purpose is used, never DATABASE_URL from .env
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

os.environ.update(
    {
        "DATABASE_URL": TEST_DATABASE_URL
        or "postgresql+psycopg://test:test@localhost:1/test",
        "REDIS_URL": "redis://localhost:1/0",
        "SLACK_BOT_TOKEN": "test-bot-token",
        "SLACK_SIGNING_SECRET": "test-signing-secret",
        "ALLOWED_SLACK_USERS": '["U_ALLOWED"]',
        "SLACK_CHANNEL_REPOSITORIES": '{"C_LINKED": "owner/repo"}',
        "GITHUB_TOKEN": "test-github-token",
        "GIT_AUTHOR_NAME": "Test Bot",
        "GIT_AUTHOR_EMAIL": "bot@example.com",
        "OPENROUTER_API_KEY": "test-openrouter-key",
        "CODER_MODELS": '["model-a", "model-b"]',
        "PR_TEXT_MODELS": '["text-model"]',
        "APP_BASE_URL": "http://testserver",
        "SESSION_SECRET": "test-session-secret",
        "TOKEN_ENCRYPTION_KEY": base64.urlsafe_b64encode(b"1" * 32).decode(),
        "SLACK_CLIENT_ID": "slack-id",
        "SLACK_CLIENT_SECRET": "slack-secret",
    }
)


def alembic_config():
    from alembic.config import Config

    return Config(Path(__file__).parent.parent / "alembic.ini")


@pytest.fixture
def session():
    """A session on the test database. Creates the tables with the real migrations."""
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    from alembic import command

    from prforge.database import SessionLocal

    command.upgrade(alembic_config(), "head")
    with SessionLocal() as session:
        yield session
