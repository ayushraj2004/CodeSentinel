# CodeSentinel

A local-first, multi-agent AI code reviewer for GitHub pull requests. Specialist agents
(bugs, security, maintainability, missing tests) review a diff using context retrieved from
your whole repository. Everything runs on your own machine with Ollama, so your code never
leaves it.

**Stack:** Python, FastAPI, Ollama, LlamaIndex, LangChain, LangGraph, Qdrant, Docker.

> **Status: Stage 1 of 8 (skeleton).** The project layout, configuration, health checks,
> API, CLI, Docker Compose and CI are in place. Indexing, the review agents and the GitHub
> integration arrive in the next stages. See [docs/architecture.md](docs/architecture.md).

## Prerequisites

- Python 3.10 or newer (3.11/3.12 recommended)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for Qdrant, and optionally Ollama)
- Git
- Free disk space: about 3 GB for the small model, about 6 GB for the 7B model

## Quick start

### 1. Install the Python package

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate

# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
pip install -e ".[dev]"
```

### 2. Configure

```bash
# macOS / Linux
cp .env.example .env
# Windows (PowerShell)
copy .env.example .env
```

Open `.env` and choose the model that fits your RAM:

| Laptop RAM | `LLM_MODEL` |
|---|---|
| 8 GB | `qwen2.5-coder:3b` (default) |
| 16 GB or more | `qwen2.5-coder:7b` |

### 3. Start the services

**Option A: everything in Docker** (Ollama + Qdrant)

```bash
docker compose up -d ollama qdrant
docker compose --profile init run --rm ollama-init   # downloads the models, once
```

**Option B: you already installed Ollama natively** (common on Windows/macOS). Skip the
Ollama container, so it does not clash with port 11434, and pull the models yourself:

```bash
docker compose up -d qdrant
ollama pull qwen2.5-coder:3b
ollama pull nomic-embed-text
```

### 4. Check that everything is ready

```bash
codesentinel doctor
```

You should see every row marked `OK`. If not, the message in the Details column tells you
the exact fix.

### 5. Run the API

```bash
codesentinel serve
```

Open <http://localhost:8000/docs>. `GET /health` says the API is up, and `GET /ready`
checks Ollama, both models and Qdrant (HTTP 503 with details if something is missing).

## Commands

| Command | What it does |
|---|---|
| `codesentinel doctor` | Checks Ollama, the two models and Qdrant. Exits with code 1 if anything fails. |
| `codesentinel config` | Prints the effective settings. |
| `codesentinel serve` | Starts the API (`--reload` for development). |
| `pytest` | Runs the tests. |
| `ruff check .` | Lints the code. |

## Running the whole thing in Docker

```bash
docker compose up -d --build
```

This also builds and starts the `api` service on port 8000. The models must already be
pulled (step 3, option A).

## Project layout

```
src/codesentinel/
  config.py        settings from environment / .env
  health.py        Ollama + Qdrant checks (used by the CLI and the API)
  cli.py           codesentinel doctor | config | serve
  api/             FastAPI app and routes
  indexing/        Stage 2: repo indexing
  diff/            Stage 3: diff parsing
  agents/          Stages 3-4: LangGraph workflow and agents
  integrations/    Stage 5: GitHub
  evaluation/      Stage 7: benchmark harness
tests/             pytest suite
docs/              architecture diagrams
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Cannot reach Ollama` | Start Ollama (`ollama serve`, the desktop app, or `docker compose up -d ollama`). Check `OLLAMA_BASE_URL` in `.env`. |
| `<model> is not installed` | Run the `ollama pull ...` command shown in the message. |
| `Cannot reach Qdrant` | Run `docker compose up -d qdrant`. Check that Docker Desktop is running. |
| `port is already allocated` for 11434 | Native Ollama already uses that port. Use Option B and do not start the Ollama container. |
| `Activate.ps1 cannot be loaded` on Windows | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again. |
| Responses are very slow | Use a smaller model (`qwen2.5-coder:3b`) and close other heavy applications. |
