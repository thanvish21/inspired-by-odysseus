# ⚓ Nostos

> **νόστος** *(nóstos)* — the ancient Greek word for the homecoming voyage.
> Where the inspiration sailed out as *Odysseus*, **Nostos** is about the return:
> bringing your AI **home** — onto your own hardware, your own data, no cloud
> round-trip required.

A **self-hosted, local-first AI workspace**. Chat with any model, hand an agent
a task and let it use tools, and give it a memory that persists across sessions
— all running on a machine you control.

> Inspired by [`pewdiepie-archdaemon/odysseus`](https://github.com/pewdiepie-archdaemon/odysseus).
> This is an **independent, from-scratch reimplementation** of the core concept
> with a different codebase, a new theme, and its own additions — not a fork or
> a copy. Shared under the same AGPL-3.0 license out of respect for the original.

---

## Why Nostos

| | Cloud assistants | **Nostos** |
|---|---|---|
| Data location | Their servers | **Your disk** |
| Model choice | Locked to vendor | **Any** OpenAI-compatible / Ollama / OpenRouter |
| Offline | No | **Yes** (local models + offline memory) |
| Cost | Per-token forever | Free with local models |
| Auditability | Black box | **Open source, AGPL** |

## Features

- **🗣️ Chat** — talk to any local model or hosted API. Streaming responses, one
  unified interface. Providers: **OpenAI**, **Ollama**, **OpenRouter**, and any
  OpenAI-compatible endpoint (vLLM, LM Studio, llama.cpp).
- **🤖 Agent** — hand it a task; it runs a bounded reason→act→observe loop with
  built-in tools (safe shell allowlist, file reading, memory read/write).
- **🧠 Memory** — persistent, **hybrid-retrieval** long-term memory (TF-IDF
  cosine + keyword overlap). Fully offline, no embedding service required.
  Import/export as JSON.
- **🔐 Auth** — bcrypt-hashed accounts, opaque bearer tokens, first-boot admin
  provisioning. Loopback-bound by default.
- **🌐 Web UI** — a clean, dependency-free single-page client (no build step).
- **🐳 One-command Docker** + **GitHub Actions CI** across Python 3.11 / 3.12.

### Additions over the original concept

- **Provider-agnostic agent loop** with a portable JSON tool-call convention
  that works even with models lacking native tool-calling — and is fully
  testable offline with a scripted provider.
- **Dependency-light memory**: no ChromaDB/ONNX requirement; the hybrid ranker
  is pure Python, so a fresh clone runs with zero model downloads.
- **Safe-by-default agent tools**: the shell tool runs from a strict allowlist,
  never a raw shell.
- **Atomic JSON persistence** for memory (temp-file + replace) to survive crashes.

---

## Architecture

```
                         ┌──────────────────────────────┐
   Browser  ───────────▶ │  FastAPI app (nostos/app.py)  │
   web/ SPA              │  CORS · GZip · bearer-token    │
                         └───────────────┬────────────────┘
                                         │
        ┌────────────────┬───────────────┼────────────────┬───────────────┐
        ▼                ▼               ▼                 ▼               ▼
   auth_routes      chat_routes     agent_routes     memory_routes      /health
        │                │               │                 │
        ▼                ▼               ▼                 ▼
   core/auth      providers/        agent/loop +      services/memory
   (bcrypt +      (OpenAI-compat,   agent/tools       (hybrid TF-IDF
    tokens)        Ollama, …)       (tool loop)        retrieval, JSON)
        │                                                  │
        └──────────────▶ core/database (SQLAlchemy + SQLite) ◀──────────┘
```

### Layout
```
nostos/
  app.py              FastAPI orchestrator + lifespan bootstrap
  cli.py              `nostos` entrypoint (uvicorn)
  config.py           env-driven settings (zero-config defaults)
  core/
    database.py       users, auth sessions, chat sessions, messages
    auth.py           bcrypt + bearer tokens + first-boot admin
  providers/
    base.py           shared streaming provider protocol
    openai_compatible.py   OpenAI / OpenRouter / vLLM / LM Studio
    ollama.py         native Ollama
    registry.py       provider wiring from settings
  agent/
    tools.py          safe built-in toolset
    loop.py           bounded reason→act→observe loop
  services/
    memory.py         hybrid-retrieval persistent memory
  routes/             auth · chat · agent · memory
web/                  dependency-free SPA (index.html + static/)
tests/                pytest suite (memory, agent, API)
```

---

## Quick start

### Docker (recommended)
```bash
git clone https://github.com/thanvish21/inspired-by-odysseus.git
cd inspired-by-odysseus
cp .env.example .env        # optional; defaults work
docker compose up -d --build
```
Open **http://localhost:7300**. The first-boot admin password is printed in the
logs:
```bash
docker compose logs nostos | grep "temporary password"
```

### Native (Python 3.11+)
```bash
git clone https://github.com/thanvish21/inspired-by-odysseus.git
cd inspired-by-odysseus
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
nostos                       # serves on http://127.0.0.1:7300
```
The temporary admin password (`captain` / printed in the terminal) appears on
first run unless you set `NOSTOS_ADMIN_PASSWORD`.

### Point it at a model
- **Local (Ollama):** `ollama serve` then `ollama pull llama3.1`. Nostos
  auto-discovers it — no key needed.
- **OpenAI:** set `OPENAI_API_KEY` in `.env`.
- **OpenRouter:** set `OPENROUTER_API_KEY`.

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `APP_BIND` | `127.0.0.1` | Interface to bind. Use `0.0.0.0` only behind a proxy/trusted LAN. |
| `APP_PORT` | `7300` | HTTP port |
| `AUTH_ENABLED` | `true` | Disable only for single-user loopback setups |
| `NOSTOS_ADMIN_USER` | `captain` | First-boot admin username |
| `NOSTOS_ADMIN_PASSWORD` | _(random)_ | Pre-seed admin password; random + log-printed if unset |
| `NOSTOS_DATA_DIR` | `./nostos-data` | SQLite DB + memory store location |
| `OPENAI_API_KEY` | — | Enables OpenAI provider |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint |
| `OPENROUTER_API_KEY` | — | Enables OpenRouter provider |

---

## API tour

```bash
# log in
TOKEN=$(curl -s localhost:7300/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"captain","password":"<from logs>"}' | jq -r .token)

# list available providers / models
curl -s localhost:7300/api/chat/providers -H "X-Auth-Token: $TOKEN"

# remember a fact, then recall it
curl -s localhost:7300/api/memory -H "X-Auth-Token: $TOKEN" \
  -H 'Content-Type: application/json' -d '{"text":"I prefer dark themes"}'
curl -s "localhost:7300/api/memory/recall?q=theme" -H "X-Auth-Token: $TOKEN"

# run the agent
curl -s localhost:7300/api/agent/run -H "X-Auth-Token: $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"provider":"ollama","model":"llama3.1","task":"List files here and summarize."}'
```

Full interactive docs at **`/docs`** (Swagger UI).

---

## Testing & quality

```bash
pytest                  # unit + integration
ruff check nostos tests # lint
```

The suite covers the hybrid memory ranker (relevance ordering, persistence,
export/import idempotency), the agent loop (tool execution, step limits, the
shell allowlist guard, tool-call parsing), and the HTTP API (auth guard, chat
session lifecycle, memory recall) using a scripted offline provider — **no
network or API keys needed to run tests.**

---

## Security notes

- Binds to **loopback by default**; never expose port 7300 directly to the
  public internet. Put it behind a reverse proxy with TLS.
- The agent shell tool is **allowlist-only** (`ls`, `cat`, `grep`, …) — it
  cannot run arbitrary commands.
- Keep `AUTH_ENABLED=true` before binding outside loopback.

## License

**AGPL-3.0-or-later** — same as the project that inspired it. If you run a
modified version as a network service, you must offer your users the source.

## Acknowledgments

Concept and feature inspiration from
[`pewdiepie-archdaemon/odysseus`](https://github.com/pewdiepie-archdaemon/odysseus).
Nostos shares none of its code — it is an independent implementation built to
explore the same idea of a local-first AI workspace.
