"""Test settings. They are set before prforge is imported, so tests never use real keys."""

import os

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
    }
)
