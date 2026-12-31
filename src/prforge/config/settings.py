from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_base_url: str = "http://localhost:8000"
    session_secret: str | None = None
    database_url: str
    redis_url: str
    slack_bot_token: str | None = None
    slack_app_token: str | None = None
    slack_signing_secret: str | None = None
    bitbucket_email: str | None = None
    bitbucket_username: str | None = None
    bitbucket_token: str | None = None
    github_token: str | None = None
    github_webhook_secret: str | None = None
    allowed_slack_users: list[str] = []
    slack_channel_repositories: dict[str, str] = {}
    git_author_name: str
    git_author_email: str
    openrouter_api_key: str | None = None
    # Coding agent models (run through OpenCode, so they need the "openrouter/" prefix).
    # Tried in order: the first one that succeeds is used.
    coder_models: list[str] = [
        "openrouter/z-ai/glm-5.3:free",
        "openrouter/openai/gpt-oss-120b",
        "openrouter/google/gemini-3.5-flash-lite",
    ]
    # Models for the commit message and PR text (sent to the OpenRouter API directly,
    # so no "openrouter/" prefix). OpenRouter tries them in order.
    pr_text_models: list[str] = [
        "google/gemini-3.5-flash-lite",
        "google/gemini-2.5-flash-lite",
    ]
    small_model: str = "google/gemini-3.5-flash-lite"

    token_encryption_key: str | None = None

    slack_client_id: str | None = None
    slack_client_secret: str | None = None

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
