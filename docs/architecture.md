# CodeSentinel — Architecture

## Overview

CodeSentinel is a local-first, multi-agent AI code reviewer. Every component runs on
your own machine; no code is sent to external APIs.

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Developer machine                          │
│                                                                     │
│  ┌──────────┐   git diff   ┌──────────────────────────────────────┐ │
│  │  GitHub  │─────────────▶│           FastAPI  :8000             │ │
│  │  webhook │◀─────────────│  /webhook  /reviews  /stats  /ready  │ │
│  └──────────┘  PR comments │         Approval queue               │ │
│                            └──────────────┬───────────────────────┘ │
│                                           │ background task         │
│                            ┌──────────────▼───────────────────────┐ │
│  ┌──────────┐  embed query │        LangGraph pipeline            │ │
│  │  Qdrant  │◀─────────────│  bug ─┐                              │ │
│  │ :6333    │──────────────▶│  sec ─┼──▶ critic ──▶ findings[]   │ │
│  └──────────┘  top-k chunks│  maint┤                              │ │
│                            │  test ┘                              │ │
│  ┌──────────┐  LLM calls   └──────────────────────────────────────┘ │
│  │  Ollama  │◀─────────────────────────────────────────────────────▶│
│  │ :11434   │                                                        │
│  └──────────┘                                                        │
│                                                                     │
│  ┌──────────────────────┐   REST /api/*   ┌──────────────────────┐  │
│  │  React dashboard     │◀───────────────▶│   FastAPI  :8000     │  │
│  │  :5173               │                 └──────────────────────┘  │
│  │  HealthScore         │                                           │
│  │  SeverityChart       │                                           │
│  │  CategoryChart       │                                           │
│  │  ReviewTable         │                                           │
│  │  FindingsPanel       │                                           │
│  └──────────────────────┘                                           │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Stages

### Stage 1 — Skeleton
Project layout, Docker Compose (Ollama + Qdrant), central config (`pydantic-settings`),
health checks, FastAPI app factory, CLI (`doctor | config | serve`), pytest suite, CI.

### Stage 2 — Repo Indexer (`src/codesentinel/indexing/`)
`codesentinel index <path>` walks every source file, chunks it with LlamaIndex
`CodeSplitter` / `SentenceSplitter`, embeds each chunk with `nomic-embed-text` via Ollama,
and upserts into a Qdrant collection.

### Stage 3 — Diff Parser + Single-Agent Review (`src/codesentinel/diff/`)
`parse_diff(raw)` turns a unified diff into `FileDiff` / `Hunk` objects.
`codesentinel review [diff_file]` retrieves the top-k relevant chunks from Qdrant,
builds a prompt, calls the Ollama LLM, and parses the JSON findings.

### Stage 4 — LangGraph Multi-Agent Flow (`src/codesentinel/agents/`)
Four specialist agents (Bug, Security, Maintainability, Test-Gap) run in parallel via
LangGraph fan-out. A Critic node deduplicates, merges and flags false-positive candidates.
Each agent has a focused system prompt; the shared `ReviewState` TypedDict carries findings
between nodes.

```
START → [bug_agent ─┐
         sec_agent  ├──▶ critic ──▶ END
         maint_agent│
         test_agent ┘]
```

### Stage 5 — FastAPI + GitHub Integration (`src/codesentinel/integrations/`, `src/codesentinel/api/routes/`)
- `POST /webhook/github` — verifies HMAC-SHA256, enqueues the PR, fires a background review task.
- `GET /reviews` / `GET /reviews/{id}` — inspect the approval queue.
- `POST /reviews/{id}/approve` — posts inline PR comments + review to GitHub.
- `POST /reviews/{id}/reject` — discards without posting.
- `APPROVAL_REQUIRED=false` — auto-posts immediately after the review completes.

### Stage 6 — React Dashboard (`dashboard/`)
Vite + React + TypeScript SPA served on `:5173` (dev) or `:80` via nginx (Docker).
Polls the API every 10 seconds.

| Component | Description |
|---|---|
| `HealthScore` | SVG circular gauge, green → amber → red |
| `SeverityChart` | Recharts bar chart — findings by severity |
| `CategoryChart` | Recharts pie chart — findings by category |
| `ReviewTable` | Queue table with Approve / Reject buttons |
| `FindingsPanel` | Expandable finding rows for the selected review |

`GET /stats` computes health score: starts at 100, subtracts weighted penalty
(critical=10, high=5, medium=2, low=1) per finding.

### Stage 7 — Evaluation Harness (`src/codesentinel/evaluation/`)
`codesentinel eval [--models m1,m2] [--catalogue bugs.json] [--output report.json]`

1. Loads a JSON catalogue of injectable bugs (8 built-in, extensible).
2. Injects each bug into a stub Python source using `difflib` (no git needed).
3. Runs the full multi-agent pipeline on the synthetic diff.
4. Scores detection via hint-keyword matching.
5. Computes precision, recall, F1 per category and severity.
6. Prints a comparison table when multiple models are specified.

### Stage 8 — Tests, CI and Docs
- `tests/test_diff.py` — diff parser edge cases
- `tests/test_agents.py` — Finding model, graph compilation, reviewer with mocked LLM
- `tests/test_evaluation.py` — injection, diff generation, metrics
- `tests/test_integrations.py` — queue thread safety
- `tests/test_api.py` — webhook, reviews, stats endpoints
- `.github/workflows/ci.yml` — Python 3.10 + 3.12 matrix, ruff lint, pytest, Node dashboard build

---

## Data flow (end-to-end)

```
1. Developer pushes a branch → GitHub fires pull_request webhook
2. POST /webhook/github → HMAC verified → PR enqueued
3. Background task:
   a. fetch_pr_diff()  → raw unified diff
   b. parse_diff()     → list[FileDiff]
   c. _retrieve_context() → top-k Qdrant chunks per file
   d. LangGraph pipeline → 4 agents in parallel → critic
   e. queue.set_findings()
4. Human opens dashboard → sees pending review + findings
5. Clicks Approve → POST /reviews/{id}/approve
   → post_review() → GitHub inline comments + APPROVE/REQUEST_CHANGES
```

---

## Configuration (`.env`)

| Variable | Default | Description |
|---|---|---|
| `LLM_MODEL` | `qwen2.5-coder:3b` | Ollama model for review |
| `EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant endpoint |
| `QDRANT_COLLECTION` | `codesentinel` | Vector collection name |
| `CHUNK_SIZE` | `512` | Tokens per chunk |
| `CHUNK_OVERLAP` | `64` | Overlap between chunks |
| `REVIEW_CONTEXT_K` | `5` | Top-k chunks retrieved per file |
| `GITHUB_TOKEN` | `` | GitHub PAT (repo + pull_requests scope) |
| `GITHUB_WEBHOOK_SECRET` | `` | Webhook HMAC secret |
| `APPROVAL_REQUIRED` | `true` | Require human approval before posting |
| `API_HOST` | `127.0.0.1` | FastAPI bind address |
| `API_PORT` | `8000` | FastAPI port |
| `LOG_LEVEL` | `INFO` | Python log level |
