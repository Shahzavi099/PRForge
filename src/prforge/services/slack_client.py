import logging

import httpx

from prforge.config import settings
from prforge.schemas.task import Task

logger = logging.getLogger(__name__)


async def post_slack_reply(task: Task):

    async with httpx.AsyncClient() as client:
        data = {
            "channel": task.reply_to.channel,
            "thread_ts": task.reply_to.thread_ts,
            "text": "👀 On it",
        }
        try:
            response = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": "Bearer " + settings.slack_bot_token},
                json=data,
            )
            data = response.json()
        except httpx.HTTPError:
            logger.exception("Slack reply failed %s")
            return False

        if not data.get("ok"):
            logger.warning("Slack reply failed %s", data.get("error"))
            return False

        return True
