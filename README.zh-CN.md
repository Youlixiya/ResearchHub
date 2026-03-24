<div align="center">
  <img src="assets/rh-logo.svg" alt="ResearchHub" width="120" height="104" />
  <h1>ResearchHub</h1>
  <p><strong>一站式 AI 驱动科研生产力平台</strong></p>
  <p>将文献管理、科研助手、代码开发、论文编写、科研绘图和智能审稿整合进统一工作流</p>

  <p><a href="./README.md">English</a> · 简体中文</p>

  <br />

  ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
  ![Vue 3](https://img.shields.io/badge/Vue_3-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white)
  ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
  ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
  ![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white)
  ![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
  ![License](https://img.shields.io/badge/License-MIT-blue?style=flat-square)

  <a href="https://youlixiya.github.io/ResearchHub/">Homepage</a> · <a href="https://github.com/Youlixiya/ResearchHub">GitHub</a>
</div>

<br />

## 功能概览

| 模块 | 说明 | 状态 |
|--------|-------------|--------|
| **文献管理** | PDF 上传、arXiv 一键导入、CVPR/ICCV/OpenReview/Semantic Scholar 批量导入、向量语义检索 | 稳定 |
| **AI 科研助手** | 多轮对话 + RAG 检索、结合上下文的创意生成、可配置 LLM 模型 | 稳定 |
| **代码开发** | AutoDL 远程算力对接、浏览器内 SSH 终端（xterm.js）、实例管理 | 稳定 |
| **论文写作** | LaTeX 编辑器与实时协作（Yjs）、AI Paper Agent 工具循环、PDF 预览与编译 | 稳定 |
| **科研绘图** | 基于 Gemini、由自然语言描述生成图表 | 进行中 |
| **智能审稿** | 结构化打分、问题发现与修改建议 | 进行中 |

### 亮点

- **RAG 流水线** — 文献分块、向量化后存入 Milvus，在 AI 对话中做语义检索
- **Paper Agent** — 自主 Agent 循环，支持工具调用（读写文件、LaTeX 编译、文献检索、网页检索、记忆等）
- **实时协作** — 基于 Yjs 的 CRDT 同步，多人同时编辑同一 LaTeX 文档
- **一键导入** — 粘贴 arXiv ID、会议论文链接或上传 PDF，自动抽取元数据
- **可插拔 LLM** — 默认 SiliconFlow（DeepSeek-V3），可切换为任意 OpenAI 兼容 API

## 架构

```
┌───────────────────────────────────────────────────────────────┐
│                         Nginx :80                             │
│                   (reverse proxy + SSE)                       │
├──────────────────────┬────────────────────────────────────────┤
│   Frontend :5173     │            Backend :8000               │
│   Vue 3 + Vite       │            FastAPI + Uvicorn           │
│   Pinia · Router     │  ┌──────┬──────┬──────┬─────────────┐ │
│   CodeMirror · Yjs   │  │Router│Schema│ Svc  │ Paper Agent  │ │
│   xterm.js · pdfjs   │  │      │      │      │ (tool loop)  │ │
│                      │  └──┬───┴──┬───┴──┬───┴──────┬──────┘ │
├──────────────────────┘     │      │      │          │        │
│            ┌───────────────┼──────┼──────┼──────────┘        │
│            ▼               ▼      ▼      ▼                   │
│  ┌──────────────┐ ┌──────────┐ ┌─────┐ ┌──────┐ ┌────────┐  │
│  │  PostgreSQL   │ │  Milvus  │ │Redis│ │MinIO │ │ Celery │  │
│  │  (metadata)   │ │ (vector) │ │     │ │(file)│ │(worker)│  │
│  └──────────────┘ └──────────┘ └─────┘ └──────┘ └────────┘  │
└───────────────────────────────────────────────────────────────┘
```

## 快速开始

### 环境要求

- [Docker](https://docs.docker.com/get-docker/) 与 Docker Compose v2+
- LLM API 密钥（推荐 [SiliconFlow](https://siliconflow.cn)，或任意 OpenAI 兼容服务商）

### 1. 克隆与配置

```bash
git clone https://github.com/Youlixiya/ResearchHub.git
cd research-agent
cp .env.example .env
```

编辑 `.env`，至少填写：

```env
LLM_API_KEY=your-siliconflow-api-key
SECRET_KEY=change-me-to-a-random-secret-key
JWT_SECRET_KEY=change-me-to-a-jwt-secret
```

### 2. 启动

```bash
docker compose up --build
```

将启动全部服务：后端 API、前端开发服务器、PostgreSQL、Redis、Milvus、MinIO、Celery Worker、Nginx。

### 3. 访问

| 服务 | 地址 |
|---------|-----|
| 前端 | http://localhost:5173 |
| 后端 API 文档 | http://localhost:8000/docs |
| Nginx（生产代理） | http://localhost |
| MinIO 控制台 | http://localhost:9001 |

首次启动会自动创建默认管理员账号。可注册新账号，或查看后端日志获取凭据。

## 开发

### Makefile 命令

```bash
make dev-up            # 启动完整开发栈（热重载）
make dev-down          # 停止前端/后端容器
make dev-restart       # 重启前端/后端容器
make dev-logs          # 跟踪后端 + 前端日志
make dev-logs-backend  # 仅跟踪后端日志
make dev-health        # 健康检查
make dev-clean         # 完全重建（重新构建镜像）
```

### 后端（Python）

```bash
cd src
uv venv && uv sync          # 创建虚拟环境并安装依赖
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 前端（Node.js）

```bash
cd web
npm install
npm run dev                  # Vite 开发服务器 :5173
```

### 数据库迁移

```bash
# 推荐：通过 Docker
bash scripts/db-migrate-docker.sh

# 或本地
cd src
POSTGRES_HOST=127.0.0.1 uv run alembic upgrade head
```

### 测试

```bash
make backend-sync-dev           # 安装开发依赖
make test-backend-agent         # Agent 单元测试
make test-backend-paper-files   # 文件工具集成测试（需 Postgres）
```

## 项目结构

```
research-agent/
├── src/                    # 后端（Python / FastAPI）
│   ├── app/
│   │   ├── core/           # 配置、数据库、安全、Milvus 客户端
│   │   ├── models/         # SQLAlchemy ORM 模型
│   │   ├── schemas/        # Pydantic 请求/响应模型
│   │   ├── routers/        # API 路由
│   │   ├── services/       # 业务逻辑层
│   │   ├── paper_agent/    # 自主 Paper Agent（工具循环、技能）
│   │   └── tasks/          # Celery 异步任务
│   ├── alembic/            # 数据库迁移
│   ├── tests/
│   └── pyproject.toml
├── web/                    # 前端（Vue 3 / TypeScript）
│   ├── src/
│   │   ├── api/            # API 客户端模块
│   │   ├── components/     # 共享组件（LaTeX 编辑器、PDF 查看器等）
│   │   ├── views/          # 各模块页面级视图
│   │   ├── stores/         # Pinia 状态管理
│   │   ├── layouts/        # 应用壳布局
│   │   └── router/
│   ├── package.json
│   └── vite.config.ts
├── nginx/                  # Nginx 反向代理配置
├── scripts/                # 工具脚本
├── docs/                   # GitHub Pages 站点
├── docker-compose.yml
├── Makefile
└── .env.example
```

## 技术栈

**后端**

- [FastAPI](https://fastapi.tiangolo.com/) — 异步 Web 框架
- [SQLAlchemy](https://www.sqlalchemy.org/) + [Alembic](https://alembic.sqlalchemy.org/) — 异步 ORM 与迁移
- [Celery](https://docs.celeryq.dev/) + Redis — 分布式任务队列
- [Milvus](https://milvus.io/) — RAG 向量数据库
- [MinIO](https://min.io/) — S3 兼容对象存储
- [Yjs](https://yjs.dev/)（pycrdt）— 实时协作 CRDT
- [uv](https://docs.astral.sh/uv/) — 快速 Python 包管理

**前端**

- [Vue 3](https://vuejs.org/) + [TypeScript](https://www.typescriptlang.org/) — 响应式 UI
- [Vite](https://vite.dev/) — 开发服务器与打包
- [Pinia](https://pinia.vuejs.org/) — 状态管理
- [CodeMirror 6](https://codemirror.net/) — 代码 / LaTeX 编辑器
- [Yjs](https://yjs.dev/) — 实时协同编辑
- [xterm.js](https://xtermjs.org/) — Web 终端
- [pdf.js](https://mozilla.github.io/pdf.js/) — PDF 渲染

## 路线图

- [x] 文献管理与多源导入
- [x] RAG 驱动的 AI 科研助手
- [x] 远程 SSH 终端的代码开发
- [x] 含 AI Paper Agent 的 LaTeX 论文写作
- [x] 多用户实时协作（Yjs/CRDT）
- [ ] 科研绘图（Gemini 集成）
- [ ] 智能论文审稿
- [ ] 带引用格式的 Word/PDF 导出
- [ ] 自定义工具插件系统
- [ ] 多语言界面（i18n）

## 参与贡献

欢迎提交 Issue 与 Pull Request。

1. Fork 本仓库
2. 新建功能分支（`git checkout -b feature/amazing-feature`）
3. 提交更改（`git commit -m 'Add amazing feature'`）
4. 推送到分支（`git push origin feature/amazing-feature`）
5. 发起 Pull Request

## 许可证

本项目采用 [MIT License](LICENSE) 授权。

---

<div align="center">
  <sub>Built with FastAPI + Vue 3 | 为科研工作者，由科研工作者打造</sub>
</div>
