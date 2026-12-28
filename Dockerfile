FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y nodejs && rm -rf /var/lib/apt/lists/* 

RUN npm install -g opencode-ai@1.19.6   

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/
WORKDIR /app

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-dev --no-install-project

COPY README.md alembic.ini ./
COPY migrations ./migrations
COPY src ./src

RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

RUN useradd --create-home prforge
USER prforge

CMD ["fastapi", "run", "src/prforge/main.py", "--host", "0.0.0.0", "--port", "8000"]