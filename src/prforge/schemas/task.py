import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SlackReply(BaseModel):
    kind: Literal["slack"] = "slack"
    channel: str
    thread_ts: str


class GithubReply(BaseModel):
    kind: Literal["github"] = "github"
    issue_number: int


class Task(BaseModel):
    text: Annotated[str, Field(min_length=1)]
    provider: Literal["github", "bitbucket"]
    repo: str
    source: Literal["slack", "github"]
    reply_to: Annotated[SlackReply | GithubReply, Field(discriminator="kind")]
    event_id: Annotated[str, Field(min_length=1)]
    requested_by: str
    branch: str | None = None
    team_id: str | None = None
    github_installation_id: int | None = None

    @field_validator("repo")
    @classmethod
    def validate_repo(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+", value):
            raise ValueError(
                f"Invalid repository format. Expected 'owner/repo', got '{value}'."
            )
        return value

    model_config = ConfigDict(extra="forbid", frozen=True)
