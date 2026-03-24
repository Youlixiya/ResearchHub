<script setup lang="ts">
import { computed, ref } from "vue";
import { storeToRefs } from "pinia";
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import {
  BookOpen,
  BotMessageSquare,
  ChevronLeft,
  Code2,
  LayoutDashboard,
  LogOut,
  PenLine,
  ScatterChart,
  ScanSearch,
  User,
} from "lucide-vue-next";

const authStore = useAuthStore();
const { user, isAuthenticated } = storeToRefs(authStore);
const router = useRouter();
const route = useRoute();

const sidebarCollapsed = ref(false);

const navItems = [
  { path: "/", label: "概览", icon: LayoutDashboard },
  { path: "/literature", label: "文献管理", icon: BookOpen },
  { path: "/assistant", label: "科研助手", icon: BotMessageSquare },
  { path: "/code-dev", label: "代码开发", icon: Code2 },
  { path: "/paper", label: "论文编写", icon: PenLine },
  { path: "/plotting", label: "科研绘图", icon: ScatterChart },
  { path: "/review", label: "智能审稿", icon: ScanSearch },
];

const currentPageTitle = computed(() => {
  const item = navItems.find((n) =>
    n.path === "/" ? route.path === "/" : route.path.startsWith(n.path)
  );
  return item?.label ?? "ResearchHub";
});

const displayName = computed(() => {
  if (!user.value) return "";
  return user.value.username || user.value.full_name || user.value.email;
});

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value;
}

function goLogin() {
  void router.push("/auth/login");
}

function goRegister() {
  void router.push("/auth/register");
}

function logout() {
  authStore.logout();
  void router.push("/auth/login");
}
</script>

<template>
  <div class="app-shell" :class="{ collapsed: sidebarCollapsed }">
    <aside class="sidebar">
      <div class="sidebar-top">
        <div class="sidebar-brand">
          <div class="brand-icon">
            <img src="/rh-logo.svg" alt="" class="brand-img" width="28" height="28" />
          </div>
          <span v-show="!sidebarCollapsed" class="brand-text">ResearchHub</span>
        </div>
        <button class="sidebar-toggle" type="button" @click="toggleSidebar" aria-label="收起侧边栏">
          <ChevronLeft :size="18" :class="{ rotated: sidebarCollapsed }" />
        </button>
      </div>

      <nav class="sidebar-nav">
        <RouterLink
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: item.path === '/' ? route.path === '/' : route.path.startsWith(item.path) }"
        >
          <component :is="item.icon" :size="20" class="nav-icon" />
          <span v-show="!sidebarCollapsed" class="nav-label">{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="sidebar-bottom">
        <template v-if="isAuthenticated && user">
          <div class="sidebar-user">
            <div class="user-avatar">
              <User :size="16" />
            </div>
            <div v-show="!sidebarCollapsed" class="user-info">
              <span class="user-name">{{ displayName }}</span>
              <span class="user-role">{{ user.role }}</span>
            </div>
          </div>
          <button type="button" class="nav-item logout-btn" @click="logout">
            <LogOut :size="20" class="nav-icon" />
            <span v-show="!sidebarCollapsed" class="nav-label">退出登录</span>
          </button>
        </template>
        <template v-else>
          <button type="button" class="btn btn-primary sidebar-auth-btn" @click="goLogin">
            <span v-if="!sidebarCollapsed">登录</span>
            <User v-else :size="18" />
          </button>
          <button type="button" class="btn btn-secondary sidebar-auth-btn" @click="goRegister">
            <span v-if="!sidebarCollapsed">注册</span>
          </button>
        </template>
      </div>
    </aside>

    <div class="main-wrapper">
      <header class="topbar">
        <div class="topbar-left">
          <h1 class="topbar-title">{{ currentPageTitle }}</h1>
        </div>
        <div class="topbar-right">
          <template v-if="isAuthenticated && user">
            <div class="topbar-user">
              <div class="topbar-avatar">
                <User :size="15" />
              </div>
              <span class="topbar-username">{{ displayName }}</span>
            </div>
          </template>
          <template v-else>
            <button type="button" class="btn btn-ghost btn-sm" @click="goLogin">登录</button>
            <button type="button" class="btn btn-primary btn-sm" @click="goRegister">注册</button>
          </template>
        </div>
      </header>
      <main class="main-content">
        <!-- fullPath 避免同 path 不同 query 时视图不更新；嵌套 outlet 仅此一处，避免与登录页抢同一个 RouterView -->
        <RouterView :key="route.fullPath" />
      </main>
    </div>
  </div>
</template>

<style scoped>
.app-shell {
  display: grid;
  grid-template-columns: var(--sidebar-w) 1fr;
  height: 100vh;
  overflow: hidden;
  transition: grid-template-columns 250ms ease;
}

.app-shell.collapsed {
  grid-template-columns: var(--sidebar-collapsed-w) 1fr;
}

.sidebar {
  height: 100%;
  background: var(--sidebar-bg);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  z-index: 100;
  border-right: 1px solid #dbeafe;
}

.sidebar-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 16px 16px;
  gap: 8px;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.brand-icon {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: #fff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.brand-img {
  display: block;
  width: 28px;
  height: 28px;
  object-fit: contain;
}

.brand-text {
  font-size: 1.05rem;
  font-weight: 800;
  color: var(--sidebar-text-active);
  letter-spacing: -0.02em;
  white-space: nowrap;
}

.sidebar-toggle {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--sidebar-text);
  cursor: pointer;
  transition: background var(--duration), color var(--duration);
}

.sidebar-toggle:hover {
  background: var(--sidebar-hover);
  color: var(--sidebar-text-active);
}

.sidebar-toggle .rotated {
  transform: rotate(180deg);
  transition: transform 250ms ease;
}

.sidebar-toggle :not(.rotated) {
  transition: transform 250ms ease;
}

.sidebar-nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  overflow-y: auto;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  color: var(--sidebar-text);
  text-decoration: none;
  font-size: 0.8125rem;
  font-weight: 500;
  transition: background var(--duration), color var(--duration);
  white-space: nowrap;
  border: none;
  background: none;
  cursor: pointer;
  width: 100%;
  text-align: left;
  font-family: inherit;
}

.nav-item:hover {
  background: var(--sidebar-hover);
  color: var(--sidebar-text-active);
}

.nav-item.active {
  background: var(--sidebar-active);
  color: var(--primary);
}

.nav-item.active .nav-icon {
  color: var(--primary);
}

.nav-icon {
  flex-shrink: 0;
}

.nav-label {
  white-space: nowrap;
  overflow: hidden;
  transition: opacity 150ms ease;
}

.collapsed .nav-label,
.collapsed .brand-text,
.collapsed .user-info {
  opacity: 0;
  width: 0;
  overflow: hidden;
}

.sidebar-bottom {
  padding: 12px 10px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  border-top: 1px solid #dbeafe;
}

.sidebar-user {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  overflow: hidden;
}

.user-avatar {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  background: rgba(30, 64, 175, 0.1);
  color: var(--primary);
}

.user-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.user-name {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--sidebar-text-active);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-role {
  font-size: 0.6875rem;
  color: var(--sidebar-text);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.logout-btn {
  color: var(--sidebar-text);
}

.logout-btn:hover {
  color: #dc2626;
  background: rgba(239, 68, 68, 0.08);
}

.sidebar-auth-btn {
  width: 100%;
  justify-content: center;
}

.main-wrapper {
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
  background: var(--bg);
}

.topbar {
  flex-shrink: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: var(--header-h);
  padding: 0 32px;
  background: rgba(248, 250, 252, 0.85);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--surface-border);
}

.topbar-title {
  margin: 0;
  font-size: 1rem;
  font-weight: 700;
  color: var(--text);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.topbar-user {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: var(--radius-md);
  background: var(--surface);
  border: 1px solid var(--surface-border);
}

.topbar-avatar {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: var(--primary-light);
  color: var(--primary);
}

.topbar-username {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text);
}

.main-content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

@media (max-width: 1024px) {
  .app-shell {
    grid-template-columns: var(--sidebar-collapsed-w) 1fr;
  }

  .sidebar-brand .brand-text,
  .sidebar-nav .nav-label,
  .sidebar-bottom .user-info,
  .sidebar-bottom .nav-label,
  .sidebar-toggle {
    display: none;
  }

  .sidebar-auth-btn span {
    display: none;
  }
}

@media (max-width: 768px) {
  .app-shell {
    grid-template-columns: 1fr;
  }

  .sidebar {
    display: none;
  }

  .topbar {
    padding: 0 16px;
  }
}
</style>
