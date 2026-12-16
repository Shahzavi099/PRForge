from redis import Redis
from rq import Queue

from prforge.config import settings

redis_conn = Redis.from_url(settings.redis_url)
task_queue = Queue("prforge", connection=redis_conn)
