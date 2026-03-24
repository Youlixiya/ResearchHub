"""论文 Agent：ToolRegistry 与 Skill 加载（无 DB / LLM）。"""

import pytest

from app.paper_agent.skill_loader import PaperSkillLoader
from app.paper_agent.tools.context import PaperToolContext
from app.paper_agent.tools.registry import PaperToolRegistry, build_default_paper_tool_registry, normalize_tool_name
from app.paper_agent.tools.skill_tools import LIST_SKILLS_TOOL, LOAD_SKILL_TOOL


def test_normalize_tool_name() -> None:
    assert normalize_tool_name("functions.read_file") == "read_file"
    assert normalize_tool_name("read-file") == "read_file"


def test_registry_definitions_shape() -> None:
    reg = build_default_paper_tool_registry()
    defs = reg.get_definitions()
    names = {d["function"]["name"] for d in defs}
    assert "read_file" in names
    assert "edit_file" in names
    assert "list_skills" not in names


def test_registry_with_skill_tools() -> None:
    reg = PaperToolRegistry()
    reg.register(LIST_SKILLS_TOOL)
    reg.register(LOAD_SKILL_TOOL)
    names = {d["function"]["name"] for d in reg.get_definitions()}
    assert "list_skills" in names
    assert "load_skill" in names


@pytest.mark.asyncio
async def test_list_skills_tool_returns_catalog() -> None:
    loader = PaperSkillLoader()
    reg = build_default_paper_tool_registry(skill_tools=[LIST_SKILLS_TOOL, LOAD_SKILL_TOOL])
    ctx = PaperToolContext(db=None, user_id=1, project_id=1, conv_id=1, skill_loader=loader)
    r = await reg.execute(ctx, "list_skills", {})
    assert "latex-workflow" in r.text or "memory-usage" in r.text


@pytest.mark.asyncio
async def test_load_skill_tool() -> None:
    loader = PaperSkillLoader()
    reg = build_default_paper_tool_registry(skill_tools=[LIST_SKILLS_TOOL, LOAD_SKILL_TOOL])
    ctx = PaperToolContext(db=None, user_id=1, project_id=1, conv_id=1, skill_loader=loader)
    r = await reg.execute(ctx, "load_skill", {"skill_id": "latex-workflow"})
    assert "read_file" in r.text or "LaTeX" in r.text


def test_skill_loader_finds_bundled_skills() -> None:
    loader = PaperSkillLoader()
    assert "latex-workflow" in loader.list_ids()
    body = loader.get_body("latex-workflow")
    assert body and "list_files" in body
