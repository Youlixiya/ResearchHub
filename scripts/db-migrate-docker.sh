#!/usr/bin/env bash
# 在 backend 容器内执行 Alembic，使用 Compose 网络内的主机名 postgres（无需改 .env）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
exec docker compose exec backend uv run alembic upgrade head
