from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings (BaseSettings):
        database_url: str
        slack_bot_token: str | None = None
        slack_app_token: str | None = None
        slack_signing_secret: str | None = None
        bitbucket_email: str | None = None
        bitbucket_username: str | None = None
        bitbucket_token: str | None = None
        github_token: str | None = None
        github_webhook_secret: str | None = None
        allowed_repositories: list[str] = []
        allowed_slack_users: list[str] = []
        


        model_config = SettingsConfigDict(env_file=".env")

settings = Settings()