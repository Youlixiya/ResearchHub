"""Paper agent 可执行工具（避免在包导入时加载全部 registry 依赖）。"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.paper_agent.tools.registry import PaperToolRegistry
    from app.paper_agent.tools.types import ToolResult

__all__ = ["PaperToolRegistry", "ToolResult", "build_default_paper_tool_registry"]


def __getattr__(name: str):
    if name == "PaperToolRegistry":
        from app.paper_agent.tools.registry import PaperToolRegistry

        return PaperToolRegistry
    if name == "ToolResult":
        from app.paper_agent.tools.types import ToolResult

        return ToolResult
    if name == "build_default_paper_tool_registry":
        from app.paper_agent.tools.registry import build_default_paper_tool_registry

        return build_default_paper_tool_registry
    raise AttributeError(name)
