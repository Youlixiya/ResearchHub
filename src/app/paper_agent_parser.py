"""论文 Agent 的 ReAct 文本解析（仅标准库，供单测与 PaperAgentService 共用）。"""

from __future__ import annotations

import json
import re
from typing import Any


class PaperAgentParser:
    """解析模型输出的 Thought / Action / Action Input / Answer。"""

    def __init__(self) -> None:
        self._action_res = (
            re.compile(
                r"(?m)^\s*\*{0,2}Action\*{0,2}\s*[:：]\s*(.+?)\s*\n\s*\*{0,2}Action\s+Input\*{0,2}\s*[:：]\s*(.+)",
                re.DOTALL,
            ),
            re.compile(
                r"Action\s*[:：]\s*(.+?)\s*\n\s*Action\s+Input\s*[:：]\s*(.+)", re.DOTALL
            ),
            re.compile(
                r"(?m)^\s*\*{0,2}Action\*{0,2}\s*[:：]\s*`?([a-zA-Z0-9_-]+)`?\s+Action\s+Input\s*[:：]\s*(.+)",
                re.DOTALL,
            ),
        )
        # 流式输出时检测是否进入最终 Answer 段落
        self.answer_start_pattern = re.compile(r"^\s*Answer\s*[:：]\s*", re.MULTILINE)
        self._line_action = re.compile(r"(?m)^\s*\*{0,2}Action\*{0,2}\s*[:：]\s*")
        self._action_input_marker = re.compile(
            r"(?mi)Action\s*\*{0,2}\s*Input\*{0,2}\s*[:：]",
        )
        self._no_arg_tools = re.compile(
            r"(?m)^\s*\*{0,2}Action\*{0,2}\s*[:：]\s*(list_files|compile_project)\b\s*$",
            re.IGNORECASE | re.MULTILINE,
        )

    @staticmethod
    def normalize_agent_text(raw: str) -> str:
        return raw.strip() if raw else raw

    def wants_tool_turn(self, raw: str) -> bool:
        if not self._line_action.search(raw):
            return False
        if self._action_input_marker.search(raw):
            return True
        return self._no_arg_tools.search(raw) is not None

    def parse_response(
        self, raw: str
    ) -> tuple[str | None, str | None, str, str | None]:
        thought = None
        thought_match = re.search(
            r"Thought\s*[:：]\s*(.+?)(?=^\s*\*{0,2}Action\*{0,2}\s*[:：]|^\s*Answer\s*[:：]|\Z)",
            raw,
            re.DOTALL | re.MULTILINE,
        )
        if thought_match:
            thought = thought_match.group(1).strip()

        answer_match = re.search(r"^\s*Answer\s*[:：]\s*(.+)", raw, re.DOTALL | re.MULTILINE)

        if self.wants_tool_turn(raw):
            act = self.match_action(raw)
            if act:
                action_name, action_input = act
                return thought, self.normalize_tool_name(action_name), action_input, None

        if answer_match:
            return thought, None, "", answer_match.group(1).strip()

        act = self.match_action(raw)
        if act:
            action_name, action_input = act
            return thought, self.normalize_tool_name(action_name), action_input, None

        if not thought and not answer_match:
            return None, None, "", raw.strip() if raw.strip() else None

        return thought, None, "", None

    def match_action(self, raw: str) -> tuple[str, str] | None:
        for cre in self._action_res:
            m = cre.search(raw)
            if m:
                name = m.group(1).strip().splitlines()[0].strip()
                return name, m.group(2).strip()
        m0 = self._no_arg_tools.search(raw)
        if m0:
            return m0.group(1).strip(), "{}"
        return None

    @staticmethod
    def normalize_tool_name(name: str) -> str:
        n = name.strip().strip("`").strip("*").strip()
        for prefix in ("functions.", "tool."):
            if n.startswith(prefix):
                n = n[len(prefix) :]
        n = n.strip().replace("-", "_").replace(" ", "_")
        return n.strip()

    @staticmethod
    def extract_json_object(s: str) -> dict[str, Any] | None:
        start = s.find("{")
        if start < 0:
            return None
        depth = 0
        i = start
        in_str = False
        esc = False
        while i < len(s):
            c = s[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            else:
                if c == '"':
                    in_str = True
                elif c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        blob = s[start : i + 1]
                        try:
                            return json.loads(blob)
                        except json.JSONDecodeError:
                            return None
            i += 1
        return None

    @classmethod
    def parse_tool_json(cls, args_str: str) -> dict[str, Any]:
        s = (args_str or "").strip()
        if not s or s == "{}":
            return {}
        if "```" in s:
            fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", s, re.IGNORECASE)
            if fence:
                s = fence.group(1).strip()
        parsed = cls.extract_json_object(s)
        if parsed is not None:
            return parsed
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return {"raw": s}
