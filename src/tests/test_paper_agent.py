"""Paper 写作 Agent：解析与 JSON 提取单元测试（不依赖数据库 / LLM）。"""

import pytest

from app.paper_agent_parser import PaperAgentParser


@pytest.fixture
def agent() -> PaperAgentParser:
    return PaperAgentParser()


def test_parse_tool_json_empty(agent: PaperAgentParser) -> None:
    assert agent.parse_tool_json("") == {}
    assert agent.parse_tool_json("  ") == {}
    assert agent.parse_tool_json("{}") == {}


def test_parse_tool_json_fenced(agent: PaperAgentParser) -> None:
    s = """```json
{"filename": "main.tex", "query": "x"}
```"""
    d = agent.parse_tool_json(s)
    assert d["filename"] == "main.tex"
    assert d["query"] == "x"


def test_extract_json_nested_and_trailing_text(agent: PaperAgentParser) -> None:
    s = 'noise {"a": {"b": 1}, "old_text": "a}b"} trailing'
    d = agent.extract_json_object(s)
    assert d is not None
    assert d["a"]["b"] == 1
    assert d["old_text"] == "a}b"


def test_parse_response_tool_before_answer(agent: PaperAgentParser) -> None:
    raw = '''Thought: 先读文件
Action: read_file
Action Input: {"filename": "main.tex"}
'''
    th, act, args, ans = agent.parse_response(raw)
    assert act == "read_file"
    assert ans is None
    assert "main.tex" in args


def test_parse_response_markdown_action(agent: PaperAgentParser) -> None:
    raw = """Thought: 列出
**Action**: list_files
**Action Input**: {}
"""
    th, act, args, ans = agent.parse_response(raw)
    assert act == "list_files"
    assert args.strip() in ("{}", "")


def test_parse_response_list_files_no_input_line(agent: PaperAgentParser) -> None:
    raw = """Thought: 看看有哪些文件
Action: list_files
"""
    th, act, args, ans = agent.parse_response(raw)
    assert act == "list_files"
    assert args == "{}"


def test_parse_response_answer_with_colon_inside(agent: PaperAgentParser) -> None:
    raw = """Thought: 完成
Answer: 已修改：标题与摘要。"""
    th, act, args, ans = agent.parse_response(raw)
    assert act is None
    assert ans is not None
    assert "摘要" in ans


def test_parse_response_tool_json_with_answer_substring(agent: PaperAgentParser) -> None:
    """JSON 内若含 Answer: 字样，仍应识别为工具轮。"""
    raw = r'''Thought: 替换
Action: edit_file
Action Input: {"filename":"a.tex","old_text":"foo\nAnswer: bar","new_text":"baz"}
'''
    th, act, args, ans = agent.parse_response(raw)
    assert act == "edit_file"
    assert ans is None
    d = agent.parse_tool_json(args)
    assert d["filename"] == "a.tex"


def test_normalize_tool_name(agent: PaperAgentParser) -> None:
    assert agent.normalize_tool_name("  read_file  ") == "read_file"
    assert agent.normalize_tool_name("`edit-file`") == "edit_file"
    assert agent.normalize_tool_name("functions.read_file") == "read_file"


def test_wants_tool_turn_action_input_fullwidth(agent: PaperAgentParser) -> None:
    raw = """Thought: t
Action：read_file
Action Input：{"filename":"x.tex"}
"""
    assert agent.wants_tool_turn(raw) is True


def test_same_line_action(agent: PaperAgentParser) -> None:
    raw = 'Thought: x\nAction: read_file Action Input: {"filename":"m.tex"}\n'
    th, act, args, ans = agent.parse_response(raw)
    assert act == "read_file"
    assert "m.tex" in args
