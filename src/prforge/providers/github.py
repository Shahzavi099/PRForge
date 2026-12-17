import base64

from prforge.config import settings


def clone_url(repo: str) -> str:
    return f"https://github.com/{repo}.git"


def auth_header() -> str:
    if not settings.githib_token:
        raise ValueError("GITHUB_TOKEN is not set")

    raw = f"x-access-token:{settings.github_token}".encode()
    return "Authorization: Basic " + base64.b64encode(raw).decode()
