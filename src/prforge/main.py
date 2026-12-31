import secrets

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from prforge.config.log import setup_logging
from prforge.config.settings import settings
from prforge.routes.connect import router as connect_router
from prforge.routes.slack import router as slack_router

setup_logging()

app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret or secrets.token_hex(32),
    https_only=settings.app_base_url.startswith("https://"),
)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


app.include_router(slack_router, tags=["slack"])
app.include_router(connect_router, tags=["oauth"])
