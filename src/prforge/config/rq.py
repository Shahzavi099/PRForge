# Settings for the RQ worker: `uv run rq worker -c prforge.config.rq`
from prforge.config import settings

# Same Redis as the app (REDIS_URL in .env → database 2)
REDIS_URL = settings.redis_url

# Queues this worker listens to
QUEUES = ["prforge"]
