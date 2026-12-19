from enum import StrEnum


class JobStatus(StrEnum):
    # saved, not queued yet (not used now; was for the Slack branch picker)
    PENDING = "pending"
    # in the Redis queue, waiting for a worker
    QUEUED = "queued"
    # a worker is running it (clone → change → push → PR)
    PROCESSING = "processing"
    # finished without errors
    COMPLETED = "completed"
    # stopped with an error; the reason is in job.error
    FAILED = "failed"
