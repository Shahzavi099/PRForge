# PRForge

[![CI](https://github.com/Shahzavi099/PRForge/actions/workflows/ci.yml/badge.svg)](https://github.com/Shahzavi099/PRForge/actions/workflows/ci.yml)

**Mention a bot in Slack, get a GitHub pull request back.**

PRForge turns a plain-language task into a code change. It clones the repository, runs an AI coding agent on a new branch, pushes the result and opens a pull request. A human always reviews and merges.

`Python 3.12` · `FastAPI` · `PostgreSQL` · `SQLAlchemy` · `Redis + RQ` · `Docker` · `OpenCode` · `OpenRouter` · `Slack and GitHub APIs`

## See it working


https://github.com/user-attachments/assets/e1041538-26b9-4f43-8c31-763c54f15ed3




These pull requests were opened by PRForge on a test project (a Laravel notes API):

| Pull request | What the bot did |
|---|---|
| [QuickNote #16](https://github.com/Shahzavi099/QuickNote/pull/16) | Added a `/stats` endpoint with a feature test (shown in the video) |
| [QuickNote #13](https://github.com/Shahzavi099/QuickNote/pull/13) | Added an endpoint to filter notes by creation date |
| [QuickNote #12](https://github.com/Shahzavi099/QuickNote/pull/12) | Added date filters to the API, with feature tests |
| [QuickNote #11](https://github.com/Shahzavi099/QuickNote/pull/11) | Removed a stray line from the README |

The AI wrote the code, the commit messages and the pull request descriptions.

## How it works

```mermaid
flowchart LR
    A[Slack mention] --> B[FastAPI webhook]
    B -->|save job| C[(PostgreSQL)]
    B -->|queue job| D[(Redis)]
    D --> E[RQ worker]
    E -->|status, PR link| C
    E --> F[Clone and create branch]
    F --> G[AI agent edits code]
    G --> H[Commit and push]
    H --> I[Open pull request]
    I -->|reply with link| A
```

1. Someone writes `@PRForge add an endpoint to filter notes by date` in a Slack channel.
2. The API verifies the request, saves a job, replies "👀 On it" in the thread and queues the work.
3. A background worker clones the repository linked to that channel and creates a branch such as `prforge/slack-46-a3f9c1-from-main`.
4. [OpenCode](https://opencode.ai) reads the code, makes the change and reviews its own diff.
5. A second, cheaper model writes the commit message and pull request text from the diff.
6. The worker pushes the branch, opens the pull request and posts the link in the Slack thread. If something fails, it posts the reason instead.

## Design decisions

- **Queue and worker instead of doing the work in the request.** Slack expects an answer within 3 seconds, but an AI job can take minutes.
- **Duplicate events are ignored.** Slack can send the same event more than once. A unique constraint on `event_id` in PostgreSQL makes sure only one job is created.
- **Slack details stay at the edge.** An adapter turns a Slack message into a common `Task` model, so another source can be added with its own adapter.
- **Fallback models.** If one coding model fails or times out, the next one in the list is tried. If the text model fails, the pull request is still opened with simple text.
- **One image, two containers.** The API and the worker run from the same Docker image with different commands, so they always have the same code and packages.
- **No open database connection during AI work.** The worker saves the job, closes its session and opens a new one for the result, because a hosted database can close a connection that stays idle for minutes.

## Security

- Slack requests are checked with an HMAC-SHA256 signature, and requests older than 5 minutes are rejected.
- Only Slack users on an allowlist can start a job, and each channel is linked to one repository.
- The bot pushes to its own `prforge/*` branch and never merges.
- The GitHub token is passed to Git for single commands. It is not saved in the cloned repository, and it is removed from Git error messages.
- The worker starts the AI agent with only the OpenRouter key in its environment, not the GitHub, Slack or database secrets.
- The API and worker containers run as a non-root user, and secrets are not stored in the image.

## Run with Docker

**You need:** Docker with Compose, a Slack app, a GitHub token and an [OpenRouter](https://openrouter.ai) API key. Git, Node.js and OpenCode are already in the image.

```bash
git clone https://github.com/Shahzavi099/PRForge.git
cd PRForge

cp .env.example .env                                  # then fill in your values
docker compose up -d --build                          # PostgreSQL, Redis, API and worker
docker compose run --rm api alembic upgrade head      # create the tables
curl http://localhost:8000/health
```

Compose sets `DATABASE_URL` and `REDIS_URL` for the containers, so you can leave those two as they are. Follow a job with `docker compose logs -f worker`, then [connect Slack](#connect-slack).

`docker-compose.prod.yaml` holds the production differences: Caddy with automatic HTTPS, a Redis password and a hosted PostgreSQL database. It needs `DOMAIN`, `REDIS_PASSWORD` and `DATABASE_URL` in `.env`:

```bash
docker compose -f docker-compose.yaml -f docker-compose.prod.yaml up -d --build
```

## Run without Docker

**You need:** Python 3.12+, [uv](https://docs.astral.sh/uv/), PostgreSQL, Redis, Git, Node.js (for OpenCode), a Slack app, a GitHub token and an [OpenRouter](https://openrouter.ai) API key.

```bash
git clone https://github.com/Shahzavi099/PRForge.git
cd PRForge

uv sync
npm install -g opencode-ai

cp .env.example .env              # then fill in your values
createdb prforge                  # the database named in DATABASE_URL
uv run alembic upgrade head       # create the tables
```

Start the API and the worker in two terminals:

```bash
uv run fastapi dev src/prforge/main.py
```

```bash
uv run rq worker -c prforge.config.rq
```

Check the API at `http://localhost:8000/health`. Interactive API docs are at `http://localhost:8000/docs`.

### Connect Slack

1. Create a Slack app with the bot scopes `app_mentions:read` and `chat:write`, and install it in your workspace.
2. Expose port 8000 with a tunnel, for example `ngrok http 8000`.
3. Under **Event Subscriptions**, set the request URL to `https://<your-tunnel>/webhooks/slack` and subscribe to `app_mention`.
4. Invite the bot to a channel, and add the channel and your Slack user ID to `.env`.

The GitHub token needs read and write access to **Contents** and **Pull requests** on the target repository.

## Tests

```bash
uv run pytest
```

Slack, GitHub and the AI models are replaced with fakes, so no real keys are needed. The duplicate-event test needs PostgreSQL and is skipped unless `TEST_DATABASE_URL` points to a test database. GitHub Actions runs every test, plus the linter, on each push to `master` and on pull requests.

## Project structure

```
src/prforge/
├── main.py          FastAPI app
├── routes/          Slack webhook: signature check, job creation
├── adapters/        Slack message → common Task
├── schemas/         Pydantic models
├── models/          SQLAlchemy models
├── services/        AI agent, Git, jobs, Slack messages
├── providers/       GitHub API
├── config/          Settings, logging, worker config
├── task_queue.py    Redis queue
└── worker.py        Runs a job from clone to pull request
migrations/          Alembic migrations
tests/               Automated tests
```

## Status and next steps

The full flow from Slack message to pull request works for one Slack workspace. The production Docker setup is tested locally, and deployment to a server is next.

Next:

- [x] Docker Compose setup for development and production
- [ ] Deploy to a server
- [ ] Run each job in its own container. The agent currently runs inside the worker container, so use it only with trusted users and repositories.
- [ ] Support more Slack workspaces
- [ ] Take tasks from GitHub issues
