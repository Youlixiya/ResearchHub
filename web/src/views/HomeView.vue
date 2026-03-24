<script setup lang="ts">
import { storeToRefs } from "pinia";
import { useAuthStore } from "../stores/auth";
import {
  ArrowRight,
  BookOpen,
  BotMessageSquare,
  Code2,
  PenLine,
  ScatterChart,
  ScanSearch,
  Sparkles,
  TrendingUp,
  Zap,
} from "lucide-vue-next";

const { isAuthenticated } = storeToRefs(useAuthStore());

const moduleEntries = [
  {
    title: "文献管理",
    desc: "支持 arXiv 一键导入、CVPR/ICCV 顶会文献引入与语义检索。",
    route: "/literature",
    icon: BookOpen,
    color: "#1E40AF",
    bg: "#EFF6FF",
  },
  {
    title: "科研助手",
    desc: "基于上下文生成创新思路、研究方案和实验建议。",
    route: "/assistant",
    icon: BotMessageSquare,
    color: "#7C3AED",
    bg: "#F5F3FF",
  },
  {
    title: "代码开发",
    desc: "对接 AutoDL 远程算力，统一管理实验与日志。",
    route: "/code-dev",
    icon: Code2,
    color: "#059669",
    bg: "#ECFDF5",
  },
  {
    title: "论文编写",
    desc: "管理 LaTeX/Word 草稿，支持导出与版本演进。",
    route: "/paper",
    icon: PenLine,
    color: "#D97706",
    bg: "#FFFBEB",
  },
  {
    title: "科研绘图",
    desc: "融合 Nano Banana，快速生成论文级科研图。",
    route: "/plotting",
    icon: ScatterChart,
    color: "#DC2626",
    bg: "#FEF2F2",
  },
  {
    title: "智能审稿",
    desc: "给出结构化评分、问题定位与修改建议。",
    route: "/review",
    icon: ScanSearch,
    color: "#0891B2",
    bg: "#ECFEFF",
  },
];

const stats = [
  { label: "核心模块", value: "6", icon: Zap },
  { label: "技术栈", value: "FastAPI + Vue", icon: TrendingUp },
  { label: "AI 驱动", value: "RAG + LLM", icon: Sparkles },
];
</script>

<template>
  <section class="page home">
    <div class="hero">
      <div class="hero-content">
        <span class="hero-badge badge badge-primary">
          <Sparkles :size="12" />
          Enterprise Research Platform
        </span>
        <h1 class="hero-title">一站式科研<br />生产力平台</h1>
        <p class="hero-desc">
          将文献、实验、写作、绘图和审稿整合进统一工作流，帮助团队更快从 idea 走向论文产出。
        </p>
        <div class="btn-row" v-if="!isAuthenticated">
          <RouterLink class="btn btn-primary btn-lg" to="/auth/register">
            立即开始
            <ArrowRight :size="16" />
          </RouterLink>
          <RouterLink class="btn btn-secondary btn-lg" to="/auth/login">
            已有账号
          </RouterLink>
        </div>
        <div class="btn-row" v-else>
          <RouterLink class="btn btn-primary btn-lg" to="/literature">
            进入工作台
            <ArrowRight :size="16" />
          </RouterLink>
        </div>
      </div>

      <div class="hero-stats">
        <div v-for="stat in stats" :key="stat.label" class="stat-card">
          <div class="stat-icon">
            <component :is="stat.icon" :size="18" />
          </div>
          <div class="stat-text">
            <strong>{{ stat.value }}</strong>
            <span>{{ stat.label }}</span>
          </div>
        </div>
      </div>
    </div>

    <div class="section-head">
      <h2 class="section-title">功能模块</h2>
      <p class="page-subtitle">覆盖科研全流程的六大核心能力</p>
    </div>

    <div class="module-grid">
      <RouterLink
        v-for="item in moduleEntries"
        :key="item.route"
        :to="item.route"
        class="module-card panel"
      >
        <div class="module-icon" :style="{ background: item.bg, color: item.color }">
          <component :is="item.icon" :size="22" />
        </div>
        <div class="module-body">
          <h3 class="module-title">{{ item.title }}</h3>
          <p class="module-desc">{{ item.desc }}</p>
        </div>
        <ArrowRight :size="16" class="module-arrow" />
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.home {
  gap: 32px;
}

.hero {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 32px;
  align-items: center;
  padding: 20px 0 8px;
}

.hero-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hero-badge {
  width: fit-content;
  padding: 4px 12px;
  font-size: 0.75rem;
}

.hero-title {
  margin: 0;
  font-size: clamp(2rem, 3.2vw, 2.8rem);
  font-weight: 800;
  line-height: 1.15;
  letter-spacing: -0.03em;
  color: var(--text);
}

.hero-desc {
  margin: 0;
  color: var(--text-secondary);
  font-size: 1rem;
  line-height: 1.7;
  max-width: 52ch;
}

.hero-stats {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 20px;
  background: var(--surface);
  border: 1px solid var(--surface-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-xs);
  transition: box-shadow var(--duration), border-color var(--duration);
}

.stat-card:hover {
  box-shadow: var(--shadow-sm);
  border-color: #CBD5E1;
}

.stat-icon {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: var(--primary-light);
  color: var(--primary);
  flex-shrink: 0;
}

.stat-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stat-text strong {
  font-size: 0.9375rem;
  font-weight: 700;
  color: var(--text);
}

.stat-text span {
  font-size: 0.75rem;
  color: var(--text-tertiary);
}

/* ─── Section ─── */

.section-head {
  display: grid;
  gap: 4px;
}

.section-title {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 700;
}

/* ─── Module Grid ─── */

.module-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.module-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 24px;
  text-decoration: none;
  color: inherit;
  transition: box-shadow var(--duration), border-color var(--duration), transform var(--duration);
  position: relative;
}

.module-card:hover {
  border-color: #CBD5E1;
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

.module-card:hover .module-arrow {
  opacity: 1;
  transform: translateX(0);
}

.module-icon {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  flex-shrink: 0;
}

.module-body {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
}

.module-title {
  margin: 0;
  font-size: 0.9375rem;
  font-weight: 700;
}

.module-desc {
  margin: 0;
  font-size: 0.8125rem;
  color: var(--text-secondary);
  line-height: 1.6;
}

.module-arrow {
  position: absolute;
  top: 24px;
  right: 24px;
  color: var(--text-tertiary);
  opacity: 0;
  transform: translateX(-4px);
  transition: opacity var(--duration), transform var(--duration);
}

@media (max-width: 1024px) {
  .module-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 860px) {
  .hero {
    grid-template-columns: 1fr;
    gap: 24px;
  }

  .hero-stats {
    flex-direction: row;
    flex-wrap: wrap;
  }

  .stat-card {
    flex: 1;
    min-width: 160px;
  }
}

@media (max-width: 768px) {
  .module-grid {
    grid-template-columns: 1fr;
  }
}
</style>
