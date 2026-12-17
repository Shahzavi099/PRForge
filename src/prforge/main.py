from fastapi import FastAPI

from prforge.config.log import setup_logging
from prforge.routes.slack import router as slack_router

setup_logging()

app = FastAPI()


@app.get("/health")
def health_check():
    return {"status": "healthy"}


app.include_router(slack_router, tags=["slack"])
