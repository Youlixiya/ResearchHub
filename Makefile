.PHONY: help dev-up dev-down dev-restart dev-ps dev-logs dev-logs-backend dev-logs-frontend dev-health dev-clean \
	test-backend-agent test-backend-paper-files backend-sync-dev e2e-agent-4dlgs-title

e2e-agent-4dlgs-title:
	cd src && uv run --extra dev python scripts/e2e_agent_rename_title_4dlgs.py

backend-sync-dev:
	cd src && uv sync --extra dev

test-backend-agent:
	cd src && PYTHONPATH=. uv run --extra dev pytest tests/test_paper_agent.py -v

test-backend-paper-files:
	cd src && \
	PYTEST_CREATE_PAPER_USER=1 \
	POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=5432 \
	POSTGRES_USER=researchhub POSTGRES_PASSWORD=researchhub_secret POSTGRES_DB=researchhub \
	PYTHONPATH=. uv run --extra dev pytest tests/test_paper_agent_file_tools_integration.py -v -m integration

DEV_SERVICES=backend frontend postgres redis minio milvus etcd worker celery-beat

help:
	@echo "ResearchHub development commands:"
	@echo "  make dev-up            # Start development stack with hot reload"
	@echo "  make dev-down          # Stop frontend/backend containers"
	@echo "  make dev-restart       # Restart frontend/backend containers"
	@echo "  make dev-ps            # Show service status"
	@echo "  make dev-health        # Check frontend/backend health"
	@echo "  make dev-clean         # Recreate development stack"
	@echo "  make dev-logs          # Follow backend and frontend logs"
	@echo "  make dev-logs-backend  # Follow backend logs"
	@echo "  make dev-logs-frontend # Follow frontend logs"
	@echo "  make backend-sync-dev        # uv sync --extra dev"
	@echo "  make test-backend-agent      # Agent unit tests (uv run)"
	@echo "  make test-backend-paper-files # Paper file integration tests (uv run, requires local 5432 + Postgres)"
	@echo "  make e2e-agent-4dlgs-title   # E2E: admin login + Agent renames 4D-LGS paper title"

dev-up:
	docker compose up -d $(DEV_SERVICES)

dev-down:
	docker compose stop backend frontend

dev-restart:
	docker compose restart backend frontend

dev-ps:
	docker compose ps

dev-logs:
	docker compose logs -f backend frontend

dev-logs-backend:
	docker compose logs -f backend

dev-logs-frontend:
	docker compose logs -f frontend

dev-health:
	@echo "==> Backend health"
	@curl -fsS http://localhost:8000/health && echo
	@echo "==> Frontend reachable"
	@curl -fsS -o /dev/null -w "HTTP %{http_code}\n" http://localhost:5173

dev-clean:
	docker compose down --remove-orphans
	docker compose up -d --build $(DEV_SERVICES)
