"""
集成测试：验证 PaperAgentService 对论文项目文件的 list / read / edit（真实 PostgreSQL）。

在宿主机跑 Docker Postgres（端口 5432）时，需把主机指向本机，例如：

  cd backend && \\
  POSTGRES_HOST=127.0.0.1 POSTGRES_USER=researchhub POSTGRES_PASSWORD=researchhub_secret POSTGRES_DB=researchhub \\
  PYTHONPATH=. python -m pytest tests/test_paper_agent_file_tools_integration.py -v -m integration

依赖：asyncpg、greenlet、与项目一致的 SQLAlchemy。
用户：库中需已有 1 个用户；或设置 PYTEST_CREATE_PAPER_USER=1 并安装 passlib[bcrypt] 自动创建。

无数据库 / 无用户且未允许创建时跳过，不视为失败。
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import select, text

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]


@pytest.fixture
async def db_session():
    from app.core.database import SessionLocal

    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
            yield db
    except Exception as exc:
        pytest.skip(f"PostgreSQL 不可达，跳过集成测试: {exc}")


@pytest.fixture
async def owner_user_id(db_session):
    from app.models.user import User, UserRole

    r = await db_session.execute(select(User).limit(1))
    u = r.scalar_one_or_none()
    if u is not None:
        return u.id

    if os.environ.get("PYTEST_CREATE_PAPER_USER") == "1":
        try:
            from passlib.context import CryptContext
        except ImportError as exc:
            pytest.skip(f"自动创建用户需要 passlib: {exc}")
        pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
        email = f"pytest-paper-{uuid.uuid4().hex[:12]}@example.invalid"
        u = User(
            email=email,
            hashed_password=pwd.hash("pytest-secret"),
            full_name="Pytest Paper Agent",
            role=UserRole.user,
        )
        db_session.add(u)
        await db_session.commit()
        await db_session.refresh(u)
        return u.id

    pytest.skip(
        "数据库中暂无用户。请先注册一个账号后再运行本集成测试；"
        "或设置 PYTEST_CREATE_PAPER_USER=1 并安装 passlib[bcrypt] 以自动创建测试用户。"
    )


@pytest.fixture
async def temp_paper_project(db_session, owner_user_id: int):
    from app.schemas.paper import ProjectCreateRequest
    from app.services.paper_service import PaperService

    name = f"pytest_agent_files_{uuid.uuid4().hex[:8]}"
    proj = await PaperService.create_project(
        db_session,
        owner_user_id,
        ProjectCreateRequest(name=name, description="", template_id=None),
    )
    pid = proj.id
    try:
        yield pid, owner_user_id
    finally:
        await PaperService.delete_project(db_session, pid, owner_user_id)


async def test_agent_list_read_edit_paper_file(db_session, temp_paper_project):
    from app.paper_agent.tools.file_tools import tool_edit_file, tool_list_files, tool_read_file
    from app.services.paper_service import PaperService

    project_id, user_id = temp_paper_project

    listed = await tool_list_files(db_session, project_id)
    assert "main.tex" in listed
    assert "Untitled" not in listed or "chars" in listed  # 列表含文件名

    body = await tool_read_file(db_session, project_id, {"filename": "main.tex"})
    assert "main.tex" in body or "FILE" in body
    assert "\\documentclass" in body
    assert "Untitled" in body

    msg, changed = await tool_edit_file(
        db_session,
        project_id,
        user_id,
        {
            "filename": "main.tex",
            "old_text": "\\title{Untitled}",
            "new_text": "\\title{PytestAgentEditOK}",
        },
    )
    assert changed is not None
    assert changed.get("action") == "update"
    assert "已替换" in msg or "替换" in msg

    files = await PaperService.list_files(db_session, project_id)
    main = next(f for f in files if f.filename == "main.tex")
    assert "PytestAgentEditOK" in main.content
    assert "Untitled" not in main.content
