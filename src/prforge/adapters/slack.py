import re

from prforge.config import settings
from prforge.schemas.slack import SlackEventCallback
from prforge.schemas.task import SlackReply, Task


def create_task(slack_event_payload: SlackEventCallback):
    slack_event = slack_event_payload.event
    slack_channel_repo = settings.slack_channel_repositories.get(slack_event.channel)
    event_text = re.sub(r"<@[A-Z0-9]+>", "", slack_event.text).strip()
    if not event_text:
        return None
    if not slack_channel_repo:
        return None

    slack_reply = SlackReply(
        channel=slack_event.channel,
        thread_ts=(slack_event.thread_ts if slack_event.thread_ts else slack_event.ts),
    )

    task = Task(
        text=event_text,
        repo=slack_channel_repo,
        provider="bitbucket",
        source="slack",
        event_id=slack_event_payload.event_id,
        requested_by=slack_event.user,
        reply_to=slack_reply,
    )
    return task
