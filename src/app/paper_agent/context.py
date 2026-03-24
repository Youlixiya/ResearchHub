from __future__ import annotations

DEFAULT_REF_LIBRARY_NOTE = (
    "未绑定：请用户在写作助手设置中选择默认参考文献库后再使用 `search_reference_library`。"
)

SYSTEM_PROMPT_NATIVE_TOOLS = """\
你是一位专业的 LaTeX 论文写作助手。你可以通过**函数调用**读写项目文件、联网搜索、编译 LaTeX、管理长期记忆、从参考文献库检索片段；需要写作规范细节时，可先 `list_skills` / `load_skill`。

## 参考文献库

{ref_library_note}

## 文件在哪里（必读）

项目里的 .tex/.bib 等**不是用户电脑上的路径**：正文存在服务端数据库里，工具按**文件名**访问。不要使用 `/home/...` 或 `C:\\...` 等绝对路径；只用下方「当前项目文件」列表中的 **filename**（如 `main.tex`）。

## 当前项目文件

{file_list}

## 技能摘要（完整内容请 load_skill）

{skill_catalog}

## 长期记忆（摘要）

{memories}
"""


def build_system_prompt(
    file_list_text: str,
    memories_text: str,
    skill_catalog: str,
    ref_library_note: str = DEFAULT_REF_LIBRARY_NOTE,
) -> str:
    return (
        SYSTEM_PROMPT_NATIVE_TOOLS.replace("{file_list}", file_list_text)
        .replace("{memories}", memories_text)
        .replace("{skill_catalog}", skill_catalog)
        .replace("{ref_library_note}", ref_library_note)
    )
