<div align="center">
  <img src="assets/rh-logo.svg" alt="ResearchHub" width="120" height="104" />
  <h1>ResearchHub</h1>
  <p><strong>一站式 AI 驱动科研生产力平台</strong></p>
  <p>将文献管理、科研助手、代码开发、论文编写、科研绘图和智能审稿整合进统一工作流</p>

  <p>English · <a href="./README.zh-CN.md">简体中文</a></p>

  <br />

  ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
  ![Vue 3](https://img.shields.io/badge/Vue_3-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white)
  ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
  ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
  ![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white)
  ![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
  ![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)

  <a href="https://youlixiya.github.io/ResearchHub/">Homepage</a> · <a href="https://github.com/Youlixiya/ResearchHub">GitHub</a>
</div>

<br />

## Features

| Module | Description | Status |
|--------|-------------|--------|
| **Literature Management** | PDF upload, arXiv one-click import, CVPR/ICCV/OpenReview/Semantic Scholar batch import, vector semantic search | Stable |
| **AI Research Assistant** | Multi-turn conversation with RAG retrieval, context-aware idea generation, configurable LLM models | Stable |
| **Code Development** | AutoDL remote compute integration, SSH terminal in browser (xterm.js), instance management | Stable |
| **Paper Writing** | LaTeX editor with real-time collaboration (Yjs), AI Paper Agent with tool-use loop, PDF preview & compile | Stable |
| **Scientific Plotting** | Gemini-powered plot generation from natural language descriptions | In Progress |
| **Intelligent Review** | Structured scoring, issue detection, and revision suggestions | In Progress |

### Highlights

- **RAG Pipeline** — Literature is chunked, embedded, and stored in Milvus for semantic retrieval during AI conversations
- **Paper Agent** — Autonomous agent loop with tool-calling (file read/write, LaTeX compile, literature search, web search, memory)
- **Real-time Collaboration** — Yjs-based CRDT synchronization enables multiple users editing the same LaTeX file simultaneously
- **One-click Import** — Paste an arXiv ID, a conference paper URL, or upload a PDF — metadata is auto-extracted
- **Pluggable LLM Backend** — Default SiliconFlow (DeepSeek-V3), easily switch to any OpenAI-compatible API

## Architecture

```
┌───────────────────────────────────────────────────────────────┐
│                         Nginx :80                             │
│                   (reverse proxy + SSE)                       │
├──────────────────────┬────────────────────────────────────────┤
│   Frontend :5173     │            Backend :8000               │
│   Vue 3 + Vite       │            FastAPI + Uvicorn           │
│   Pinia · Router     │  ┌──────┬──────┬──────┬─────────────┐ │
│   CodeMirror · Yjs   │  │Router│Schema│ Svc  │ Paper Agent  │ │
│   xterm.js · pdfjs   │  │      │      │      │ (tool loop)  │ │
│                      │  └──┬───┴──┬───┴──┬───┴──────┬──────┘ │
├──────────────────────┘     │      │      │          │        │
│            ┌───────────────┼──────┼──────┼──────────┘        │
│            ▼               ▼      ▼      ▼                   │
│  ┌──────────────┐ ┌──────────┐ ┌─────┐ ┌──────┐ ┌────────┐  │
│  │  PostgreSQL   │ │  Milvus  │ │Redis│ │MinIO │ │ Celery │  │
│  │  (metadata)   │ │ (vector) │ │     │ │(file)│ │(worker)│  │
│  └──────────────┘ └──────────┘ └─────┘ └──────┘ └────────┘  │
└───────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) & Docker Compose v2+
- An LLM API key ([SiliconFlow](https://siliconflow.cn) recommended, or any OpenAI-compatible provider)

### 1. Clone & configure

```bash
git clone https://github.com/Youlixiya/ResearchHub.git
cd research-agent
cp .env.example .env
```

Edit `.env` and fill in at minimum:

```env
LLM_API_KEY=your-siliconflow-api-key
SECRET_KEY=change-me-to-a-random-secret-key
JWT_SECRET_KEY=change-me-to-a-jwt-secret
```

### 2. Launch

```bash
docker compose up --build
```

This starts all services: backend API, frontend dev server, PostgreSQL, Redis, Milvus, MinIO, Celery worker, and Nginx.

### 3. Open

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API Docs | http://localhost:8000/docs |
| Nginx (production proxy) | http://localhost |
| MinIO Console | http://localhost:9001 |

The system auto-creates a default admin account on first launch. Register a new account or check backend logs for credentials.

## Development

### Makefile Commands

```bash
make dev-up            # Start full development stack with hot reload
make dev-down          # Stop frontend/backend containers
make dev-restart       # Restart frontend/backend containers
make dev-logs          # Tail backend + frontend logs
make dev-logs-backend  # Tail backend logs only
make dev-health        # Health check
make dev-clean         # Full recreate (rebuild images)
```

### Backend (Python)

```bash
cd src
uv venv && uv sync          # Create venv and install dependencies
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend (Node.js)

```bash
cd web
npm install
npm run dev                  # Vite dev server at :5173
```

### Database Migrations

```bash
# Via Docker (recommended)
bash scripts/db-migrate-docker.sh

# Or locally
cd src
POSTGRES_HOST=127.0.0.1 uv run alembic upgrade head
```

### Testing

```bash
make backend-sync-dev           # Install dev dependencies
make test-backend-agent         # Agent unit tests
make test-backend-paper-files   # File tools integration tests (needs Postgres)
```

## Project Structure

```
research-agent/
├── src/                    # Backend (Python / FastAPI)
│   ├── app/
│   │   ├── core/           # Config, database, security, Milvus client
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic request/response schemas
│   │   ├── routers/        # API route handlers
│   │   ├── services/       # Business logic layer
│   │   ├── paper_agent/    # Autonomous Paper Agent (tool loop, skills)
│   │   └── tasks/          # Celery async tasks
│   ├── alembic/            # Database migrations
│   ├── tests/
│   └── pyproject.toml
├── web/                    # Frontend (Vue 3 / TypeScript)
│   ├── src/
│   │   ├── api/            # API client modules
│   │   ├── components/     # Shared components (LaTeX editor, PDF viewer, etc.)
│   │   ├── views/          # Page-level views for each module
│   │   ├── stores/         # Pinia state management
│   │   ├── layouts/        # App shell layouts
│   │   └── router/
│   ├── package.json
│   └── vite.config.ts
├── nginx/                  # Nginx reverse proxy config
├── scripts/                # Utility scripts
├── docs/                   # GitHub Pages website
├── docker-compose.yml
├── Makefile
└── .env.example
```

## Tech Stack

**Backend**
- [FastAPI](https://fastapi.tiangolo.com/) — async web framework
- [SQLAlchemy](https://www.sqlalchemy.org/) + [Alembic](https://alembic.sqlalchemy.org/) — async ORM & migrations
- [Celery](https://docs.celeryq.dev/) + Redis — distributed task queue
- [Milvus](https://milvus.io/) — vector database for RAG
- [MinIO](https://min.io/) — S3-compatible object storage
- [Yjs](https://yjs.dev/) (pycrdt) — CRDT for real-time collaboration
- [uv](https://docs.astral.sh/uv/) — fast Python package manager

**Frontend**
- [Vue 3](https://vuejs.org/) + [TypeScript](https://www.typescriptlang.org/) — reactive UI
- [Vite](https://vite.dev/) — dev server & bundler
- [Pinia](https://pinia.vuejs.org/) — state management
- [CodeMirror 6](https://codemirror.net/) — code/LaTeX editor
- [Yjs](https://yjs.dev/) — real-time collaborative editing
- [xterm.js](https://xtermjs.org/) — web terminal
- [pdf.js](https://mozilla.github.io/pdf.js/) — PDF rendering

## Roadmap

- [x] Literature management with multi-source import
- [x] RAG-powered AI research assistant
- [x] Code development with remote SSH terminal
- [x] LaTeX paper writing with AI Paper Agent
- [x] Real-time multi-user collaboration (Yjs/CRDT)
- [ ] Scientific plotting (Gemini integration)
- [ ] Intelligent paper review
- [ ] Export to Word/PDF with citation formatting
- [ ] Plugin system for custom tools
- [ ] Multi-language UI support (i18n)

## Contributing

Contributions are welcome! Please feel free to submit issues and pull requests.

1. Fork this repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the [MIT License](LICENSE).

---

<div align="center">
  <sub>Built with FastAPI + Vue 3 | Made for researchers, by researchers</sub>
</div>
