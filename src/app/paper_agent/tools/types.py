from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from app.paper_agent.tools.context import PaperToolContext

ToolRunFn = Callable[[PaperToolContext, dict[str, Any]], Awaitable["ToolResult"]]


@dataclass
class ToolResult:
    text: str
    file_changed: dict[str, str] | None = None


@dataclass
class RegisteredTool:
    name: str
    description: str
    parameters: dict[str, Any]
    run: ToolRunFn
