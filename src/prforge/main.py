import logging

from fastapi import FastAPI

from prforge.routes.slack import router as slack_router

app = FastAPI()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


app.include_router(slack_router, tags=["slack"])
