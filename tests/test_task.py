import pytest
from pydantic import ValidationError

from prforge.adapters.slack import create_task
from prforge.schemas.slack import SlackAppMention, SlackEventCallback
from prforge.schemas.task import SlackReply, Task


def slack_event(text="<@UBOT> fix the bug", channel="C_LINKED", thread_ts=None):
    return SlackEventCallback(
        type="event_callback",
        event_id="Ev1",
        team_id="T1",
        event=SlackAppMention(
            type="app_mention",
            user="U_ALLOWED",
            text=text,
            channel=channel,
            ts="100.1",
            thread_ts=thread_ts,
        ),
    )


def task_for(repo):
    return Task(
        text="fix the bug",
        repo=repo,
        provider="github",
        source="slack",
        event_id="Ev1",
        requested_by="U_ALLOWED",
        reply_to=SlackReply(channel="C_LINKED", thread_ts="100.1"),
    )


def test_slack_message_becomes_a_task():
    task = create_task(slack_event(), "owner/repo")
    assert task.text == "fix the bug"  # the mention is removed
    assert task.repo == "owner/repo"  # chosen by the route
    assert task.reply_to.thread_ts == "100.1"


def test_reply_stays_in_an_existing_thread():
    task = create_task(slack_event(thread_ts="50.5"), "owner/repo")
    assert task.reply_to.thread_ts == "50.5"


def test_mention_without_text_is_ignored():
    assert create_task(slack_event(text="<@UBOT>  "), "owner/repo") is None


def test_channel_without_a_repo_is_ignored():
    assert create_task(slack_event(channel="C_UNKNOWN"), None) is None


@pytest.mark.parametrize("repo", ["owner/repo", "my-org/my.repo_1", " owner/repo "])
def test_valid_repo_names(repo):
    assert task_for(repo).repo == repo.strip()


@pytest.mark.parametrize("repo", ["repo", "a/b/c", "owner/", "owner/re po", "a/b;ls"])
def test_invalid_repo_names(repo):
    with pytest.raises(ValidationError):
        task_for(repo)
