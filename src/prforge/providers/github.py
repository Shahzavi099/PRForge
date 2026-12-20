import base64

import httpx

from prforge.config import settings

BASE_URL = "https://api.github.com"
API_VERSION = "2022-11-28"


def clone_url(repo: str) -> str:
    return f"https://github.com/{repo}.git"


def auth_header() -> str:
    token = _token()

    raw = f"x-access-token:{token}".encode()
    return "Authorization: Basic " + base64.b64encode(raw).decode()


def _client() -> httpx.Client:
    headers = {
        "Authorization": f"Bearer {_token()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
    }
    return httpx.Client(base_url=BASE_URL, headers=headers, timeout=30)


def _token() -> str:
    if not settings.github_token:
        raise ValueError("GITHUB_TOKEN is not set")
    return settings.github_token


def open_pull_request(repo: str, head: str, base: str, title: str, body: str):
    with _client() as client:
        response = client.post(
            url=f"/repos/{repo}/pulls",
            json={"title": title, "head": head, "base": base, "body": body},
        )
        response.raise_for_status()
        return response.json()["html_url"]
