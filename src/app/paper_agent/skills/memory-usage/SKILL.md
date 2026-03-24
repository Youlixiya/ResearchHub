---
id: memory-usage
name: 长期记忆
description: 何时保存与检索项目级长期记忆（preference/context/knowledge/decision）。
---

## 何时 save_memory

- 用户明确偏好（模板、术语、期刊格式要求）。
- 需要跨会话记住的决策或背景（课题组要求、论文主题约束）。

`category` 取值：`preference`、`context`、`knowledge`、`decision`。

## 何时 search_memory

- 用户问题可能依赖过往约定或项目背景时，先 `search_memory` 再回答或改文。

## 与系统注入的关系

对话开始时系统可能已注入部分相关记忆摘要；仍可在对话中主动搜索以获取更全信息。
