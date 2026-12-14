from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class SlackUrlVerification(BaseModel):
    type: Literal["url_verification"]
    challenge: str
    token: str

    model_config = ConfigDict(extra="ignore")


class SlackAppMention(BaseModel):
    type: Literal["app_mention"]
    user: str
    text: str
    channel: str
    ts: str
    thread_ts: str | None = None
    bot_id: str | None = None

    model_config = ConfigDict(extra="ignore")


class SlackEventCallback(BaseModel):
    type: Literal["event_callback"]
    event_id: str
    team_id: str
    event: SlackAppMention

    model_config = ConfigDict(extra="ignore")


SlackPayload = Annotated[
    SlackUrlVerification | SlackEventCallback, Field(discriminator="type")
]
