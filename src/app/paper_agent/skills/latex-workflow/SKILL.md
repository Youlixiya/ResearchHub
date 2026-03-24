---
id: latex-workflow
name: LaTeX 修改流程
description: 在服务端论文项目中安全读写 .tex/.bib 的推荐步骤与注意事项。
---

## 文件与路径

项目文件保存在服务端数据库中，只能通过**文件名**（如 `main.tex`、`refs.bib`）访问，不要使用本机绝对路径。

## 推荐流程

1. 需要时先 `list_files` 确认文件名。
2. 用 `read_file` 读取；大文件用 `start_line` / `end_line` 分段。
3. 小范围修改用 `edit_file`：`old_text` 必须从最近一次 `read_file` 的正文中**原样复制**连续片段，保证唯一匹配。
4. 仅有完整新全文时才用 `write_file` 覆盖。
5. 修改后可用 `compile_project` 验证能否编译；编译成功后用户侧可自动刷新 PDF 预览。
6. 需要引用用户文献库中的论述时，使用 `search_reference_library`（需已绑定参考文献库）。

## 回答用户

完成工具操作后，用自然语言（Markdown）向用户说明结果；不要编造未执行的修改。
