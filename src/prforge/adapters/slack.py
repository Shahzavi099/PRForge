import re

from prforge.schemas.slack import SlackEventCallback
from prforge.schemas.task import SlackReply, Task


def create_task(
    slack_event_payload: SlackEventCallback,
    repo: str | None,
    team_id: str | None = None,
    github_installation_id: int | None = None,
) -> Task | None:
    slack_event = slack_event_payload.event
    event_text = re.sub(r"<@[A-Z0-9]+>", "", slack_event.text).strip()
    if not event_text:
        return None
    if not repo:
        return None

    slack_reply = SlackReply(
        channel=slack_event.channel,
        thread_ts=(slack_event.thread_ts if slack_event.thread_ts else slack_event.ts),
    )

    task = Task(
        team_id=team_id,
        github_installation_id=github_installation_id,
        text=event_text,
        repo=repo,
        provider="github",
        source="slack",
        event_id=slack_event_payload.event_id,
        requested_by=slack_event.user,
        reply_to=slack_reply,
    )
    return task
