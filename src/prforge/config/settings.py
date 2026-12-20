from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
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
    coder_model: str = "openrouter/z-ai/glm-5.3:free"
    pr_text_model: str = "google/gemini-3.5-flash-lite"
    backup_small_model: str = "google/gemini-2.5-flash-lite"
    small_model: str = "google/gemini-3.5-flash-lite"
    backup_model: str = "openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
