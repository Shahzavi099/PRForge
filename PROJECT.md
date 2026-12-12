# PRForge: Project Plan

> An AI coding agent that turns task requests from any app into tested pull requests, with a human always reviewing before merge.

**Resume line:**
> **PRForge**: Multi-channel AI coding agent (GitHub, Telegram, Slack) that turns task requests into tested pull requests. Pluggable adapter architecture, swappable AI engines, sandboxed execution, human-in-the-loop review.
> *FastAPI · Docker · GitHub API · Slack/Telegram APIs · LLM agents*

---

## 1. What it does (in simple words)

Think of it as **a junior developer you can message from any app**:

1. You give a task: "Add translations to the Payment Link page".
2. The app (GitHub, Telegram, Slack…) tells the PRForge server about it.
3. The server replies "👀 On it" and puts the task in a queue.
4. A worker clones the repo into a safe, temporary Docker container and creates a new branch.
5. The AI agent works in a loop: **think → act (search, read, edit, run tests) → look at the result → repeat**.
6. The worker commits, pushes the branch and opens a PR.
7. The bot replies where the task came from: "✅ PR ready: link".
8. A human reviews it, then requests changes (the bot continues on the same branch) or merges.

**The AI never touches the main branch. It only proposes changes through a PR.**

**In one line:** message in an app → server → AI edits the code in a sandbox → PR → human reviews.

### Simple meanings of the words used
| Word | Easy meaning |
|---|---|
| **Webhook** | The app (GitHub/Slack) calls my server's URL when something happens, like "someone mentioned the bot" |
| **Adapter** | A small translator: turns each app's message into my one common `Task` format |
| **Queue** | A to-do list of tasks. The server adds to it, the worker takes from it. |
| **Worker** | The background process that actually does the slow work (clone, AI, PR) |
| **Sandbox / Docker container** | A safe, throwaway box where the AI edits code. Deleted after the job. |
| **Agent** | An AI that can use tools (read files, edit, run tests) in a loop until the task is done |
| **Agent loop** | think → act → look at the result → repeat |
| **Tool use** | The AI can't touch files itself. It says "run this tool", my code runs it and sends back the result. |
| **Engine** | Which AI agent does the coding (OpenCode, Claude Code, or my own loop) |
| **Human-in-the-loop** | A person always reviews and decides to merge. The bot never merges. |

### How the AI agent works (easy version)
The model only ever sends text. I give it a list of tools it may ask for:
- `read_file`: "show me this file"
- `write_file`: "change this file"
- `run`: "run this command" (search, tests)

The AI replies "please run `read_file` on `login.py`". My code runs it and sends back the file.
The AI reads it, asks for the next tool, and so on. When it stops asking for tools, the task is done and its final message becomes the PR description.

---

## 2. Multi-app input (adapters)

Every app gets a small **adapter** that converts its message into one common `Task`.
The rest of the system doesn't care where the task came from.

```
GitHub    ─┐
Telegram  ─┤
Discord   ─┼──► Adapter ──► Task {text, repo, source, reply_to} ──► Queue ──► Worker ──► PR
Slack     ─┤                                                                          │
Web form  ─┘                              ◄──── reply posted back to the source ──────┘
```

| App | Trigger | Priority |
|---|---|---|
| **GitHub Issues** | Label `ai-fix` or comment `/fix` | 1st: simplest, the task and PR live in one place |
| **Telegram** | Message the bot | 2nd: the easiest bot API, proves the adapter design |
| **Discord** | @mention in a server | Optional |
| **Slack** | @mention in a channel / DM (`app_mention` / `message.im`) | Later: use a **personal** workspace, not the company one |
| **Web dashboard** | Form: repo + task, with a live status page | Later: good for demos |
| **Linear / Jira** | Assign a ticket to the bot | Stretch goal |

Each adapter must:
- Verify the request is genuine (webhook signature / secret token)
- Respond fast (Slack needs a reply within 3s) and do the real work in the background
- Ignore duplicate events (store the event ID)
- Know how to post the reply back to its source

---

## 3. Multi-agent / multi-engine

### a) Swappable AI engines
The worker calls an **engine** through one interface, so the AI can be changed by config:

```
ENGINE=opencode   MODEL=<free model>     # default, free
ENGINE=claude     MODEL=claude-sonnet-...  # stronger, for hard tasks
ENGINE=custom     # my own tool loop (read_file / write_file / run) via the LLM API
```

- **OpenCode** (`opencode run "task"`): open-source agent, works with free models
- **Claude Code headless** (`claude -p "task"`): optional, paid
- **Custom loop:** written from scratch to learn how tool use works (step limit, timeouts)

Idea: benchmark engines on success rate, time and cost, which makes a good interview talking point.

### b) Multi-agent pipeline (advanced phase)
Split the work across specialised agents instead of one agent doing everything:

```
Planner  ──► Coder  ──► Tester  ──► Reviewer  ──► open PR
(reads task,  (edits    (runs tests,  (checks the diff for
 finds files,  code)     sends         quality & task match;
 writes plan)            failures      can send back to Coder)
                         back to Coder)
```

Only after the single-agent version works end to end.

---

## 4. Architecture

```
FastAPI server  (webhooks from each app, job status API)
     │
     ▼
Queue  (FastAPI BackgroundTasks first → Redis + worker later)
     │
     ▼
Worker  → fresh Docker container → git clone → branch → engine runs → commit → push
     │
     ▼
GitHub API  (open PR, link the issue)  →  adapter posts the reply back
```

### Safety rules
- A fresh container per job, with no secrets inside except what's needed
- Push only to `prforge/*` branches. Never push to `main`. Branch protection on.
- Step limit, timeout and cost cap per job
- Allowlist of users and repos allowed to trigger the bot
- Store every job: task, steps, status, duration and errors

---

## 5. Tech stack & setup

- **Python 3.12 + uv** (uv ≈ Composer: `uv add pkg`, `uv run ...`)
- **FastAPI** for the server, **Pydantic** for validation (≈ Laravel Form Requests)
- **Docker** for the sandbox, **Git** for the repo work
- **OpenCode** as the AI agent (free model / OpenRouter free tier / Ollama local)
- **ngrok or Cloudflare Tunnel** so webhooks reach localhost while developing
- **Redis**, later, for a proper queue

Accounts (all free): GitHub (test repo + token / GitHub App), Telegram bot (BotFather), personal Slack workspace.

### Hosting
1. Develop locally with ngrok.
2. Deploy with docker-compose on **Oracle Cloud Always Free**, or **Contabo/Hetzner (~€5/mo)**.
3. ❌ Not Vercel/Netlify (serverless timeouts, no Docker). ⚠️ Render/Railway free tiers sleep, so use them for the API only.
4. Free alternative: run the heavy job on **GitHub Actions** and keep the API tiny.

---

## 6. Learning plan (30% learning, 70% coding)

### Day 1: Basics
- [ ] uv basics: `uv add`, `uv run`, `pyproject.toml`
- [ ] FastAPI: in-memory "tasks" CRUD (GET/POST/PUT/DELETE) with Pydantic models
- [ ] Explore `http://localhost:8000/docs`
- [ ] async basics: `async def` + `await` for I/O. Plain `def` for blocking code.

**Don't learn yet:** databases, SQLAlchemy, Celery, auth, testing. Add them when needed.

### Week 1: GitHub adapter + pipeline skeleton
- [ ] Define the common `Task` model (Pydantic)
- [ ] `/webhooks/github` endpoint, verify the GitHub signature, react to label `ai-fix` / comment `/fix`
- [ ] Comment "👀 On it" on the issue
- [ ] Background job: clone the test repo, create branch `prforge/issue-<n>`
- [ ] Run `opencode run "<task>"` in the repo
- [ ] Commit, push, open the PR via the GitHub API, comment the PR link on the issue

### Week 2: Robustness
- [ ] Run each job inside a Docker container
- [ ] Timeouts, error messages posted back, duplicate-event handling
- [ ] Engine interface (`opencode` / `custom`) chosen by config
- [ ] Follow-ups: a PR comment → the bot pushes another commit on the same branch

### Week 3: Multi-app + polish
- [ ] Telegram adapter (proves the adapter design)
- [ ] Slack adapter (personal workspace)
- [ ] docker-compose (api + worker + redis) and deploy to a VPS
- [ ] README with an architecture diagram, demo GIF/video, live `/docs` link

### Later / stretch
- [ ] Multi-agent pipeline (Planner → Coder → Tester → Reviewer)
- [ ] Web dashboard with job history and live status
- [ ] Engine benchmark (free vs paid models)
- [ ] Linear/Jira adapter

---

## 7. Interview talking points
- **Problem:** turning a plain-language task into a reviewable PR without a developer doing the boilerplate
- **Why FastAPI:** async I/O, fast webhook acks, Pydantic validation, auto docs
- **Design:** adapters (multi-app) + engine interface (multi-model) keep the core independent
- **Safety:** sandboxed containers, branch-only pushes, human review, cost and step limits
- **Trade-offs:** free vs paid models (quality vs cost), BackgroundTasks vs a real queue

---

## 8. Errors and where to import them from

**How to find any error's module:** read the last line of the traceback, e.g. `sqlalchemy.exc.IntegrityError: ...`. Everything before the last dot is the module (`sqlalchemy.exc`), and the last part is the class (`IntegrityError`).

### SQLAlchemy (`from sqlalchemy.exc import ...`)
| Error | When it happens |
|---|---|
| `IntegrityError` | A database rule is broken: duplicate unique value (e.g. `event_id`), missing `NOT NULL` value, bad foreign key |
| `OperationalError` | Database is down or unreachable, or the password is wrong |
| `ProgrammingError` | Bad SQL, or a table that doesn't exist (e.g. forgot `alembic upgrade head`) |
| `NoResultFound` | Asked for exactly one row and got none |

### Others (not database errors)
| Error | Module | When |
|---|---|---|
| `ValidationError` | `pydantic` | Data doesn't match a Pydantic model (e.g. a bad `Task`) |
| `ValueError`, `KeyError` | built in (no import) | Normal Python errors |

**Rule:** for database rule errors, always use the one from `sqlalchemy.exc`, not Python's built-in ones.

---

## 9. Where to import things from

### Tricks
1. **Let the IDE do it:** type the name (e.g. `IntegrityError`), then use the **lightbulb / Quick Fix** on the red underline (`Ctrl + .` in VS Code) → "Add import". Check that it picks the right library.
2. **Copy from the docs' examples:** every docs page (FastAPI, SQLAlchemy, Pydantic) shows the import line at the top of its examples.
3. **Traceback / error:** the full name, e.g. `sqlalchemy.exc.IntegrityError`, *is* the import path.
4. **Ask Python:** `uv run python -c "import sqlalchemy.exc; print(dir(sqlalchemy.exc))"` lists what's inside a module.
5. **Look at your own files:** you've probably imported it before.

### Rule of thumb: what does the thing do?
| What it is | Module |
|---|---|
| Column types, `func`, `create_engine`, `MetaData`, `text` | `sqlalchemy` |
| Anything about models and sessions: `Mapped`, `mapped_column`, `Session`, `sessionmaker`, `DeclarativeBase`, `relationship` | `sqlalchemy.orm` |
| Errors | `sqlalchemy.exc` (see section 8) |
| Postgres-only types (`JSONB`) | `sqlalchemy.dialects.postgresql` |
| Validation models: `BaseModel`, `Field`, `ConfigDict`, `field_validator`, `ValidationError` | `pydantic` |
| `.env` settings: `BaseSettings`, `SettingsConfigDict` | `pydantic_settings` |
| Server parts: `FastAPI`, `Depends`, `Request`, `HTTPException`, `Header`, `BackgroundTasks` | `fastapi` |
| Type helpers: `Annotated`, `Literal` | `typing` |
| Dates and times | `datetime` |
| Our own code | `prforge.<file>`, e.g. `prforge.models`, `prforge.database`, `prforge.schemas.task` |

**Easy to mix up:** anything with **"orm"** (models, sessions) comes from `sqlalchemy.orm`, and everything else database-related comes from `sqlalchemy`.

### Our project's imports (cheat sheet)
| Name | Import from |
|---|---|
| `settings` | `prforge.config` |
| `Base`, `SessionLocal`, `get_session`, `engine` | `prforge.database` |
| `Job` | `prforge.models` |
| `Task`, `GithubReply`, `SlackReply` | `prforge.schemas.task` |
| `create_job` | `prforge.services.jobs` |

**Note:** `model_dump()` and similar are **methods**: call them on the object (`task.reply_to.model_dump()`), never import them.

---

## Next project after this
**RAG document Q&A API:** upload PDFs, ask questions, get streamed answers with page citations
(FastAPI + Postgres/pgvector + LLM API + background ingestion).
