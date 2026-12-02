# AI Engineering Company Project — Student Template

[![4Geeks Academy](https://img.shields.io/badge/4Geeks-Academy-blue)](https://4geeksacademy.com)
[![AI Engineering](https://img.shields.io/badge/track-AI%20Engineering-green)](https://4geeksacademy.com/es/programas-de-carrera/ingenieria-ia)

_Base template for transversal projects in the AI Engineering Career Program — 4Geeks Academy._

_Estas instrucciones tambien estan disponibles en [espanol](./README.es.md)._

---

## RAG knowledge base

Sales questions are answered from the official Nexova documents in `docs/company-knowledge-base/`. The pipeline is `setup()` and `embed()` in `data/process/rag.py`, then `retrieve()`, `generate_answer()` and `query()` in `data/pipelines/rag.py`. The existing FastAPI app in `services/api` exposes `POST /knowledge/query`. The page is `uis/knowledge-query/`, served at `/conocimiento`.

The root `pyproject.toml` and `uv.lock` stay because the statement fixes those commands and paths:

- Line 59: install with `uv add` (Qdrant client, an embeddings library, the generation SDK, FastAPI), never `pip install` or `pipenv`.
- Lines 68–72: chunking in `data/process/rag.py`, retrieval in `data/pipelines/rag.py`, the HTTP endpoint in `services/api/`, the UI in `uis/`, and the unit tests in `tests/pipelines/test_rag.py`.
- Line 114: `python -m pytest tests/pipelines/test_rag.py`.

That root project is only for `data/` and `tests/`. `services/api` keeps its own `pyproject.toml` and `uv.lock`. FastAPI, uvicorn and the auth libraries live there. The knowledge router is mounted in `services/api/app/main.py`. It does not start a second app.

Qdrant is declared in `docker-compose.yml`. With `QDRANT_URL` empty, the Python client uses its embedded engine and stores data in `data/qdrant/`, which is gitignored and recreated by `setup()`.

```bash
uv sync --all-groups
cp .env.example .env
# Fill EMBEDDING_* and GENERATION_* with two different 4Geeks model IDs when you have them.
# Without those values the live model calls refuse to run. They do not invent an answer.
docker compose up -d qdrant   # optional; omit it to use the embedded engine
uv run python -m data.process.rag
cd services/api && uv sync
cd ../..
export PYTHONPATH=.:packages:services/api
export JWT_SECRET=local-dev-only
services/api/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
uv run python -m pytest tests/pipelines/test_rag.py
```

The query page is `http://127.0.0.1:8000/conocimiento`. `RAG_EMBED_BACKEND=fastembed` indexes with a local open-source model so retrieval can be exercised. That model is not the 4Geeks embeddings model. `uv run python -m data.eval.recall_at_3` prints `BLOCKED_HITL` for the official criterion unless the remote embeddings settings are present. The design note is [docs/rag/rag-design.md](docs/rag/rag-design.md).

## LangGraph support agent

The graph is `services/api/app/agent/`. `services/api/app/main.py` mounts `POST /agent/query` and `GET /agent/runs/{run_id}` on the same FastAPI app. The page at `/agente` shows a RAG run and a ticket-tool run side by side.

Nodes: `receive_question`, `route_sources`, `retrieve_context`, `lookup_ticket`, `report_ticket`, `generate_answer`, `compose_sources`, `refuse_empty`, `insufficient_context`. A conditional edge after `route_sources` sends the question to the knowledge base, the ticket tool, or both, from the wording alone. `query()` stays the monolithic RAG helper and is not a graph node.

The ticket tool is read-only. By default it calls `get_incident` / `list_incidents` in `services/api/incident_store.py` — the same functions behind `GET /api/incidents` and `GET /api/incidents/{id}`. It does not create, update, or delete incidents. The HTTP routes require a bearer token; the in-process reader checks that same token and does not keep it in the trace. Set `INCIDENT_API_BASE_URL` to call those routes over HTTP instead. `INCIDENT_API_TOKEN` is optional and only used for that HTTP hop. Both stay empty in `.env.example`.

The call waits at most 4 seconds (`TICKET_TOOL_TIMEOUT_SECONDS`). A timeout, an error, a missing token, or a missing ticket returns “I couldn't confirm that ticket's status right now.” (Spanish: “No pude confirmar el estado de ese ticket ahora mismo.”). The answer does not invent a status.

The support agent still has no inventory tool and does not answer stock questions. Equipment stock is the inventory API under `/inventory` (SQLModel, PostgreSQL). That API is not a tool of the graph.

```bash
uv run python -m pytest tests/pipelines/test_agent_graph.py tests/pipelines/test_agent_routing.py
cd services/api && uv run pytest
PYTHONPATH=services/api:. uv run python -m app.agent.export_trace
PYTHONPATH=services/api:. uv run python -m app.agent.export_compare
```

[docs/langgraph/trace-full-run.json](docs/langgraph/trace-full-run.json) starts with the live `POST /agent/query` trace copied from [evidence/llm-live/02-api-agent-query.txt](evidence/llm-live/02-api-agent-query.txt). That answer keeps the 22% fee and names Marcos Ibáñez. [docs/langgraph/traces-side-by-side.json](docs/langgraph/traces-side-by-side.json) puts that same trace next to a ticket trace read from the incident manager. The pytest log of that live run is [evidence/llm-live/01-pytest-agent-live.txt](evidence/llm-live/01-pytest-agent-live.txt): 22 passed, 0 skipped. This VM still skips the live eval when `GENERATION_*` and `EMBEDDING_*` are empty. A stand-in does not pass that criterion.
The checked-in export [docs/langgraph/trace-full-run.json](docs/langgraph/trace-full-run.json) is derived from the instrumented live capture in [docs/langgraph/evidence/r25-instrumented/](docs/langgraph/evidence/r25-instrumented/). `PYTHONPATH=services/api uv run python -m app.agent.export_trace` rewrites that file's evidence path into the repo and leaves embedding usage null, because the harness did not collect it. Node names, `run_id`, checkpoints and generation tokens are the measured values: fee run `8d1bc6df-340e-4f11-920e-dc8ff9d109c4` (661 prompt + 293 completion = 954), outside-corpus run `58100d65-a9a4-46e9-9adf-bfbe3deebc7f` with generation tokens null. The harness `run_trace.py` stays in that evidence folder. It points at the machine where it was captured, so it is not a repo script and pytest does not collect it. A routing test may still stub `retrieve` and `generate_answer`; that stub is not the published trace. Without the two model settings in this process, the live pytest skips and does not invent an answer.

---

## Containers

Development runs from the repository root:

```bash
make up
```

`make up` fills the gitignored `.env` (it does not print secrets) and runs `docker compose up --build`. Three processes come up on the network `monorepo-dev`:

| URL | Process |
| --- | --- |
| http://127.0.0.1:3000 | Next.js portal. The ticket calls this app `website`. In this fork the app is `uis/portal`, started by `uis/website`. |
| http://127.0.0.1:3001 | Next.js backoffice. It calls the API at `http://services:8000`. |
| http://127.0.0.1:8000/health | FastAPI. `GET /health` returns `{"status":"ok"}`. |

`docker compose ps` shows the health of each service. Inside the network the API is `services` and Qdrant is `qdrant`. The browser uses the published ports, because a browser on the host cannot resolve Docker DNS. The production runbook is [docs/container/RUNBOOK.md](docs/container/RUNBOOK.md). This checkout has not been deployed to a VPS.

## Purpose

This repository is the **starter template** for transversal projects. You will work on real company scenarios (Brasaland, TrackFlow, Nexova), building deliverables that map to course milestones (Web, Programming, Backend, Telemetry, RAG, Agents, Workflows, Real-time).

- Create a template from this repository.
- Replace the placeholder `CONTEXT.md` with your assigned company context.
- Use `skills/` and the directory-level `README.md` files as working guidance.

---

## How to start

1. **Use this repository as a template** and create your own project repo.
2. **Clone** your repository (or open it in Codespaces).
3. **Replace** `CONTEXT.md` with the full context for your assigned company.
4. **Read this folder guide** and open the `README.md` of the folder you are working in.
5. **Start implementing** in the right folder — do not dump everything in the root.
6. **Document** what you add: each new app, service, agent, or pipeline gets a subfolder + README.

---

## How to think about this monorepo

You are building **one company** across many milestones and projects. Each top-level folder has a **single responsibility** — like a real engineering team repo.

| Layer               | Folders                           | What lives here                                                  |
| ------------------- | --------------------------------- | ---------------------------------------------------------------- |
| **Company context** | `CONTEXT.md`                      | Domain facts, field names, constraints for your assigned company |
| **User-facing**     | `uis/`, `services/`               | Frontends and backends users (or operators) interact with        |
| **Data**            | `data/`                           | Raw files, pipelines, processed datasets, evaluation sets        |
| **AI**              | `agents/`, `skills/`, `mcps/`     | Agents, reusable agent capabilities, MCP tool servers            |
| **Automation**      | `workflows/`                      | n8n flows and cross-system orchestration                         |
| **Reuse**           | `packages/`, `shared/`            | Shared types, SDKs, schemas, templates                           |
| **Operations**      | `infra/`, `scripts/`, `internal/` | Docker, deploy configs, one-off scripts, internal CLIs           |
| **Documentation**   | `docs/`                           | Architecture, decisions, conventions for the whole repo          |

**Rule of thumb:** if it has a UI → `uis/`. If it exposes an API or runs in the background → `services/`. If it moves or transforms data → `data/`. If an AI model does the work → `agents/` (+ `skills/` or `mcps/` as needed).

---

## Current project status

> 💡 This repository is now the **cumulative Nexova Solutions monorepo** used across 4Geeks milestones.
>
> - `CONTEXT.md` contains the selected Nexova company briefing.
> - Root `AGENTS.md`, `memory-bank/`, `.agents/`, `PROJECT_STATE.md`, and `noema.project.yaml` provide the current agent/development governance layer.
> - `.agents/` is for coding-agent instructions; the existing `agents/` and `skills/` folders remain product/runtime namespaces for Nexova.
> - The current milestone now contains complete source implementations for the public website and independent internal backoffice; dependency install/build/runtime evidence is still pending.
> - The root npm workspace includes `uis/website`, `uis/backoffice`, `packages/shared`, and the evidence-backed shared `packages/design-system`.
> - No backend is introduced by this milestone because the rubric does not require one and no current persistence/API need justifies it.

---

## Folder guide — what goes where

Read the linked `README.md` inside each folder before you start coding there.

### Root files

| Path                         | Purpose                                                                   | What you do here                                                                                              |
| ---------------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| [`CONTEXT.md`](./CONTEXT.md) | Single source of truth for your company (Brasaland, TrackFlow, or Nexova) | **First step:** copy your assigned company briefing here so every app, agent, and prompt uses the same domain |
| `docker-compose.yml`         | Local dev orchestration for the whole stack                               | Keep at repo root — wires `services/`, databases, and other containers from one place                         |
| `README.md` / `README.es.md` | This guide                                                                | Orientation — you are here                                                                                    |

### `uis/` — user interfaces

**Purpose:** All frontend applications — anything a human sees and clicks.

**Put here:**

- Public website (`website/`)
- Internal admin / backoffice (`backoffice/`)
- Customer portals, loyalty apps, Streamlit/Gradio tools, dashboards with a UI

**Examples:** corporate landing page, operations backoffice, loyalty portal, telemetry dashboard UI

→ See [`uis/README.md`](./uis/README.md)

### `services/` — centralized company API (FastAPI)

**Purpose:** One **centralized FastAPI backend** for the whole company — a single entry point that keeps complexity low as the project grows.

**Put here:**

- One main FastAPI app (e.g. `api/`) with routers/modules per domain (locations, menus, sales, telemetry, etc.)
- Background workers only when they truly need to run separately from the API

**Recommendation:** avoid splitting into many microservices early. Add endpoints to the same FastAPI app; extract a worker only when necessary.

**Examples:** `/locations`, `/menus`, `/sales/reports`, webhook handlers, scheduled jobs

→ See [`services/README.md`](./services/README.md)

### `data/` — datasets, pipelines, and evaluation

**Purpose:** Everything data-related, from raw files to production-ready tables.

| Subfolder                                       | Purpose                      | What you do here                                                          |
| ----------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------- |
| [`data/raw/`](./data/raw/README.md)             | Untouched source data        | Store dumps, exports, sample CSVs/JSON — document origin and PII rules    |
| [`data/pipelines/`](./data/pipelines/README.md) | ETL/ELT jobs                 | Write ingestion, cleaning, and transformation scripts                     |
| [`data/process/`](./data/process/README.md)     | Clean / intermediate outputs | Save artifacts produced by pipelines (features, aggregates, clean tables) |
| [`data/eval/`](./data/eval/README.md)           | Quality measurement          | Golden sets, RAG/agent eval datasets, experiment metrics                  |

**Flow:** `raw` → `pipelines` → `process` → consumed by `services/`, `uis/`, or `agents/`. Use `eval` to prove quality.

### Sales forecast

Monthly revenue forecast for Nexova. Entry point: `scripts/train_sales_forecast.py`. Definitions, the 8-year/2-year split, and how to run it: [`pipelines/README.md`](./pipelines/README.md). Series: `data/raw/nexova_sales.csv` (official file, see `data/raw/SALES_DATASET.md`). Spanish: [`pipelines/README.es.md`](./pipelines/README.es.md).

### `agents/` — AI agents

**Purpose:** Autonomous or semi-autonomous AI assistants for the company.

**Put here:**

- One subfolder per agent (e.g. `support-agent/`, `onboarding-agent/`)
- Agent config, prompts, tools wiring, tests
- Start from [`agents/_template/`](./agents/_template/README.md) when creating a new agent

**Examples:** customer support bot, employee onboarding copilot, training assistant

→ See [`agents/README.md`](./agents/README.md)

### `skills/` — reusable agent capabilities

**Purpose:** Packaged instructions + scripts that agents (or you in Cursor) reuse across the repo.

**Put here:**

- Skills for data analysis, code review, scraping, research, etc.
- Each skill = a folder with `SKILL.md`, optional scripts and resources

**Example included:** `skills/data-analysis/` (pandas cleaning script + metrics reference)

→ See [`skills/README.md`](./skills/README.md)

### `mcps/` — Model Context Protocol servers

**Purpose:** Bridge AI models to your systems — databases, APIs, GitHub, custom tools.

**Put here:**

- One subfolder per MCP server (e.g. `database-mcp/`, `github-mcp/`)
- Tool definitions, resources, and server config

**When to use:** when an agent needs live access to data or actions your codebase alone cannot provide

→ See [`mcps/README.md`](./mcps/README.md)

### `workflows/` — automation and orchestration

**Purpose:** Connect systems without writing full apps — scheduled jobs, webhooks, notifications.

**Put here:**

- n8n workflow exports, Make/Zapier configs, or orchestration docs
- Flows that link `services/`, `data/pipelines/`, and `agents/`

**Examples:** new-order → Slack alert, nightly ETL trigger, lead → CRM sync

→ See [`workflows/README.md`](./workflows/README.md)

### `packages/` — shared libraries

**Purpose:** Versionable code reused by multiple apps, agents, or pipelines.

**Put here:**

- Shared TypeScript types (`packages/shared/` → `@repo/shared-types`)
- UI component libraries, API clients, analytics SDKs

**Rule:** if `uis/` and `services/` both need the same interface → extract it here

→ See [`packages/README.md`](./packages/README.md)

### `shared/` — loose shared assets

**Purpose:** Resources that are not a full package — schemas, templates, static assets, short docs.

**Put here:**

- JSON schemas, email templates, OpenAPI specs, design tokens
- Anything reused but too small or non-code for `packages/`

→ See [`shared/README.md`](./shared/README.md)

### `docs/` — cross-cutting documentation

**Purpose:** Architecture and decisions that span the whole company project.

**Put here:**

- System architecture diagrams, ADRs, security/observability guides
- Conventions not tied to one app or agent

→ See [`docs/README.md`](./docs/README.md)

### `infra/` — infrastructure and deployment

**Purpose:** How the company project runs in Docker, cloud, or CI.

**Put here:**

- Dockerfiles, Terraform, K8s manifests, Nginx configs, CI/CD pipelines

**Keep at repo root:** `docker-compose.yml` — orchestrates local dev for `services/`, databases, and other containers from one place.

→ See [`infra/README.md`](./infra/README.md)

### `scripts/` — helper scripts

**Purpose:** Small, repeatable automation — not full apps.

**Put here:**

- Setup scripts, seed data generators, lint wrappers, one-off migrations
- Document each script: what it does, args, and how to run it

**Difference from `internal/`:** scripts are usually single files; `internal/` tools are structured projects with their own deps and tests.

→ See [`scripts/README.md`](./scripts/README.md)

### `internal/` — internal developer tools

**Purpose:** Robust utilities for the engineering team.

**Put here:**

- CLIs, packaged migration tools, prompt evaluators
- Tools with their own `package.json`, tests, and install steps

→ See [`internal/README.md`](./internal/README.md)

---

## Where should I put this?

Quick decision guide:

```text
Does it have buttons and screens?          → uis/
Does it run on a server / API / queue?     → services/
Is it raw or transformed data?             → data/raw/ or data/process/
Does it move data between systems?         → data/pipelines/
Do you measure AI/pipeline quality?        → data/eval/
Is it an AI assistant with a goal?         → agents/
Is it a reusable AI capability/instruction?→ skills/
Does AI need to call external tools/APIs?  → mcps/
Is it n8n / scheduled automation?          → workflows/
Will 2+ folders import the same code?      → packages/
Is it a schema/template/asset, not a lib?  → shared/
Is it architecture or team-wide docs?      → docs/
Is it docker-compose for local dev?        → repo root
Is it Docker / deploy / cloud config?      → infra/
Is it a one-off script?                    → scripts/
Is it a CLI tool with its own package?     → internal/
```

---

## Repository structure (tree)

```text
ai-engineering-company-project-monorepo/
├── README.md / README.es.md   # This guide
├── CONTEXT.md                 # ← Replace with your company briefing
├── docker-compose.yml         # ← Local dev orchestration (repo root)
├── uis/                       # Frontends (website, backoffice, dashboards)
├── services/                  # Centralized FastAPI company API
├── data/
│   ├── raw/                   # Source datasets
│   ├── pipelines/             # ETL/ELT jobs
│   ├── process/               # Clean / intermediate outputs
│   └── eval/                  # Evaluation sets and metrics
├── agents/                    # AI agents (+ _template/ starter)
├── skills/                    # Reusable agent skills
├── mcps/                      # MCP servers for tool access
├── workflows/                 # n8n and automation flows
├── packages/                  # Shared libraries (@repo/shared-types, …)
├── shared/                    # Schemas, templates, loose assets
├── docs/                      # Architecture and cross-cutting docs
├── infra/                     # Docker, Terraform, deployment
├── scripts/                   # Helper scripts
└── internal/                  # Internal CLIs and dev tools
```

---

## Links

- [4Geeks Academy — AI Engineering](https://4geeksacademy.com/es/programas-de-carrera/ingenieria-ia)
- [How to start a coding project](https://4geeks.com/lesson/how-to-start-a-project)

---

## Incident analysis

Internal tool for the Nexova support CSV. The rules live in `packages/incident_analysis` and are shared by the script and the API. Customer emails are never printed, returned, or stored.

```bash
python scripts/analyze.py scripts/incidents-nexova.csv
```

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r services/api/requirements.txt
PYTHONPATH=packages:services/api uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The supplier directory is at `http://127.0.0.1:8000/proveedores`. `cd services/api && uv run seed` loads the 15 Nexova contracts from `scripts/nexova-supplier-BRIEFING.es.md`. Details: `services/api/README.md` and `uis/backoffice/README.md`.

## Contributors

This template was built as part of the 4Geeks Academy AI Engineering Career Program by [@marcogonzalo](https://www.linkedin.com/in/marcogonzalo) and [@alesanchezr](https://x.com/alesanchezr) and many other contributors. Find out more about our [AI Engineering Course](https://4geeksacademy.com/en/career-programs/ai-engineering), and [other courses](https://4geeksacademy.com/en/program-comparison).

You can find other templates and resources like this at the [4Geeks Academy GitHub page](https://github.com/4geeksacademy).

_This template is maintained by 4Geeks Academy for the AI Engineering track. For exclusive use in the programme._


## Public website (milestone)

Static site for **Nexova Solutions** (4Geeks milestone "Your Company's Public Website").

| File | Purpose |
|---|---|
| `index.html` | Landing page (Spanish): hero "Media cara", key figures, services, why Nexova, benefits, how we work (honeycomb office), sectors, locations, FAQ, CTA |
| `application.html` | Service request form (companies only) |
| `validation.js` | Vanilla form validation: blur/input/change/submit/reset, specific Spanish messages, error summary, conditional sub-sections, `?tipo=seleccion|soporte|formacion` deep links, simulated success with no network requests |
| `assets/js/experience.js` | Progressive scroll layer: ceramic flip between four portraits, gesture frame sequences and the honeycomb office. Skipped with `prefers-reduced-motion`, Save-Data or no JS; the page is complete without it |
| `assets/` | Derived images (AVIF/WebP), frame sequences, self-hosted fonts (OFL), logo and favicon |
| `docs/public-website/ASSET_MANIFEST.md` | Master → derivative hashes and exact derivation settings |

**Stack:** HTML + Tailwind CSS v4 (browser runtime `@tailwindcss/browser@4`, tokens in `@theme`) + vanilla JS. No build step, no `package.json`, no animation libraries.

**Allowed custom CSS** (inside the `text/tailwindcss` block only): `@theme` tokens, `@font-face`, one `@keyframes`, and the two pinned-scene rules (`[data-mode="scrolly"]` height and sticky stage).

**Shared blocks:** `TOKENS`, `HEADER` and `FOOTER` are duplicated in both pages between `<!-- …:BEGIN/END -->` markers. They are identical except for in-page link prefixes (`#…` on index, `index.html#…` on application) and the header CTA.

### Run locally or in Codespaces

```bash
npx --yes serve -l 3000
```

Open `http://localhost:3000`. In Codespaces, set port 3000 visibility to **Public** before running PageSpeed Insights on the forwarded URL.

`serve.json` sets `"cleanUrls": false` so `application.html?tipo=…` deep links keep their query string under `serve` (without it, serve 301-redirects to `/application` and drops `?tipo`).
