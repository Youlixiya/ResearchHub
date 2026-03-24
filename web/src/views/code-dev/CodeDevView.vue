<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { useAuthStore } from "../../stores/auth";
import {
  listInstances,
  getTokenStatus,
  powerOn,
  powerOff,
  releaseInstance,
} from "../../api/modules/code-dev";
import type { InstanceItem } from "../../api/modules/code-dev";
import {
  Bot,
  Key,
  Plug,
  Plus,
  RefreshCw,
  Server,
  Terminal,
} from "lucide-vue-next";

import TokenConfigModal from "./TokenConfigModal.vue";
import InstanceCreateModal from "./InstanceCreateModal.vue";
import InstanceList from "./InstanceList.vue";
import WebTerminal from "./WebTerminal.vue";
import type { ManualSSH } from "./WebTerminal.vue";
import ClaudeSetupModal from "./ClaudeSetupModal.vue";
import SSHConnectPanel from "./SSHConnectPanel.vue";
import type { SSHProfile } from "./SSHConnectPanel.vue";

const authStore = useAuthStore();

type TabId = "ssh" | "pro";
const activeTab = ref<TabId>("ssh");

// ── SSH Manual mode ──
const manualSsh = ref<ManualSSH | null>(null);
const sshTerminalRef = ref<InstanceType<typeof WebTerminal> | null>(null);
const showClaudeModalSSH = ref(false);

function handleManualConnect(profile: SSHProfile) {
  manualSsh.value = { host: profile.host, port: profile.port, password: profile.password };
  setTimeout(() => {
    sshTerminalRef.value?.connect();
  }, 150);
}

// ── Pro API mode ──
const tokenConfigured = ref(false);
const instances = ref<InstanceItem[]>([]);
const listLoading = ref(false);
const actionLoading = ref<Record<string, boolean>>({});
const selectedInstanceUuid = ref("");
const refreshTimer = ref<number | null>(null);

const showTokenModal = ref(false);
const showCreateModal = ref(false);
const showClaudeModalPro = ref(false);
const error = ref("");

const proTerminalRef = ref<InstanceType<typeof WebTerminal> | null>(null);

async function checkToken() {
  try {
    const status = await getTokenStatus();
    tokenConfigured.value = status.configured;
  } catch {
    tokenConfigured.value = false;
  }
}

async function loadInstances() {
  if (!tokenConfigured.value) return;
  listLoading.value = true;
  error.value = "";
  try {
    const data = await listInstances(1, 50);
    instances.value = data.items;
  } catch (e: any) {
    error.value = e.response?.data?.detail || "加载实例列表失败";
  } finally {
    listLoading.value = false;
  }
}

async function handlePowerOn(uuid: string) {
  actionLoading.value[uuid] = true;
  try {
    await powerOn(uuid);
    await pollInstanceStatus(uuid);
  } catch (e: any) {
    error.value = e.response?.data?.detail || "开机失败";
  } finally {
    actionLoading.value[uuid] = false;
  }
}

async function handlePowerOff(uuid: string) {
  actionLoading.value[uuid] = true;
  try {
    await powerOff(uuid);
    await pollInstanceStatus(uuid);
  } catch (e: any) {
    error.value = e.response?.data?.detail || "关机失败";
  } finally {
    actionLoading.value[uuid] = false;
  }
}

async function handleRelease(uuid: string) {
  if (!confirm("确认释放该实例？释放前请先关机，数据将被清除且不可恢复。")) return;
  actionLoading.value[uuid] = true;
  try {
    await releaseInstance(uuid);
    instances.value = instances.value.filter((i) => i.uuid !== uuid);
    if (selectedInstanceUuid.value === uuid) {
      selectedInstanceUuid.value = "";
    }
  } catch (e: any) {
    error.value = e.response?.data?.detail || "释放失败";
  } finally {
    actionLoading.value[uuid] = false;
  }
}

async function pollInstanceStatus(uuid: string) {
  for (let i = 0; i < 20; i++) {
    await new Promise((r) => setTimeout(r, 3000));
    await loadInstances();
    const inst = instances.value.find((item) => item.uuid === uuid);
    if (inst && (inst.status === "running" || inst.status === "stopped" || inst.status === "shutdown")) {
      break;
    }
  }
}

function handleConnect(uuid: string) {
  selectedInstanceUuid.value = uuid;
  setTimeout(() => {
    proTerminalRef.value?.connect();
  }, 100);
}

function handleTokenSaved() {
  checkToken().then(() => {
    if (tokenConfigured.value) loadInstances();
  });
}

function handleInstanceCreated(_uuid: string) {
  showCreateModal.value = false;
  loadInstances();
}

function startAutoRefresh() {
  stopAutoRefresh();
  refreshTimer.value = window.setInterval(() => {
    if (activeTab.value === "pro" && tokenConfigured.value) loadInstances();
  }, 30000);
}

function stopAutoRefresh() {
  if (refreshTimer.value !== null) {
    clearInterval(refreshTimer.value);
    refreshTimer.value = null;
  }
}

onMounted(async () => {
  await checkToken();
  startAutoRefresh();
});

onBeforeUnmount(() => {
  stopAutoRefresh();
});
</script>

<template>
  <section class="page code-dev-page">
    <header class="page-head">
      <div class="page-head-row">
        <div>
          <h1 class="page-title">代码开发平台</h1>
          <p class="page-subtitle">通过 SSH 连接远程 GPU 机器，使用 Claude Code 进行开发。</p>
        </div>
      </div>
    </header>

    <!-- Tabs -->
    <div class="tabs-bar">
      <button
        :class="['tab-btn', { active: activeTab === 'ssh' }]"
        @click="activeTab = 'ssh'"
      >
        <Plug :size="14" /> SSH 终端
      </button>
      <button
        :class="['tab-btn', { active: activeTab === 'pro' }]"
        @click="activeTab = 'pro'; if (tokenConfigured) loadInstances();"
      >
        <Server :size="14" /> AutoDL Pro 管理
      </button>
    </div>

    <!-- ═══════ Tab: SSH Manual ═══════ -->
    <template v-if="activeTab === 'ssh'">
      <div class="panel">
        <div class="panel-header">
          <div class="panel-header-left">
            <div class="panel-icon" style="background: #EFF6FF; color: #1E40AF;">
              <Plug :size="18" />
            </div>
            <h3 class="panel-title">SSH 连接</h3>
          </div>
        </div>
        <SSHConnectPanel @connect="handleManualConnect" />
      </div>

      <!-- Terminal -->
      <div class="panel terminal-panel">
        <div class="panel-header">
          <div class="panel-header-left">
            <div class="panel-icon" style="background: #0F172A; color: #60A5FA;">
              <Terminal :size="18" />
            </div>
            <h3 class="panel-title">Web 终端</h3>
          </div>
          <div class="panel-header-actions">
            <button
              v-if="manualSsh"
              class="btn btn-secondary btn-sm"
              @click="showClaudeModalSSH = true"
            >
              <Bot :size="14" /> 部署 Claude Code
            </button>
          </div>
        </div>

        <div v-if="!manualSsh" class="terminal-placeholder">
          <Terminal :size="32" style="color: var(--text-tertiary); opacity: 0.4;" />
          <p>填写上方 SSH 连接信息后点击「连接终端」</p>
        </div>

        <WebTerminal
          v-else
          ref="sshTerminalRef"
          :auth-token="authStore.accessToken"
          :manual-ssh="manualSsh"
        />
      </div>
    </template>

    <!-- ═══════ Tab: AutoDL Pro ═══════ -->
    <template v-if="activeTab === 'pro'">
      <!-- Token status -->
      <div class="panel" style="padding: 16px 24px;">
        <div class="pro-token-bar">
          <span v-if="tokenConfigured" class="badge badge-accent">Token 已配置</span>
          <span v-else class="badge badge-warning">Token 未配置</span>
          <button class="btn btn-secondary btn-sm" @click="showTokenModal = true">
            <Key :size="12" /> {{ tokenConfigured ? '管理 Token' : '配置 Token' }}
          </button>
          <span class="pro-hint">
            需要「容器实例 Pro」权限，普通实例请使用「SSH 终端」标签。
          </span>
        </div>
      </div>

      <!-- Instance list panel -->
      <div v-if="tokenConfigured" class="panel">
        <div class="panel-header">
          <div class="panel-header-left">
            <div class="panel-icon" style="background: #ECFDF5; color: #059669;">
              <Server :size="18" />
            </div>
            <h3 class="panel-title">实例列表</h3>
            <span v-if="instances.length" class="badge badge-primary">{{ instances.length }}</span>
          </div>
          <div class="panel-header-actions">
            <button class="btn btn-ghost btn-sm" :disabled="listLoading" @click="loadInstances">
              <RefreshCw :size="14" :class="{ spinning: listLoading }" /> 刷新
            </button>
            <button class="btn btn-accent btn-sm" @click="showCreateModal = true">
              <Plus :size="14" /> 创建实例
            </button>
          </div>
        </div>

        <p v-if="error" class="status status-error" style="margin-bottom: 12px;">{{ error }}</p>

        <InstanceList
          :instances="instances"
          :loading="listLoading"
          :action-loading="actionLoading"
          @power-on="handlePowerOn"
          @power-off="handlePowerOff"
          @release="handleRelease"
          @connect="handleConnect"
        />
      </div>

      <!-- Pro Terminal panel -->
      <div v-if="tokenConfigured" class="panel terminal-panel">
        <div class="panel-header">
          <div class="panel-header-left">
            <div class="panel-icon" style="background: #0F172A; color: #60A5FA;">
              <Terminal :size="18" />
            </div>
            <h3 class="panel-title">Web 终端</h3>
          </div>
          <div class="panel-header-actions">
            <button
              v-if="selectedInstanceUuid"
              class="btn btn-secondary btn-sm"
              @click="showClaudeModalPro = true"
            >
              <Bot :size="14" /> 部署 Claude Code
            </button>
          </div>
        </div>

        <div v-if="!selectedInstanceUuid" class="terminal-placeholder">
          <Terminal :size="32" style="color: var(--text-tertiary); opacity: 0.4;" />
          <p>从实例列表中点击「连接」以打开终端</p>
        </div>

        <WebTerminal
          v-else
          ref="proTerminalRef"
          :instance-uuid="selectedInstanceUuid"
          :auth-token="authStore.accessToken"
        />
      </div>
    </template>

    <!-- Modals -->
    <TokenConfigModal
      v-if="showTokenModal"
      @close="showTokenModal = false"
      @saved="handleTokenSaved"
    />
    <InstanceCreateModal
      v-if="showCreateModal"
      @close="showCreateModal = false"
      @created="handleInstanceCreated"
    />
    <ClaudeSetupModal
      v-if="showClaudeModalPro && selectedInstanceUuid"
      :instance-uuid="selectedInstanceUuid"
      @close="showClaudeModalPro = false"
      @done="showClaudeModalPro = false"
    />
    <ClaudeSetupModal
      v-if="showClaudeModalSSH && manualSsh"
      :ssh-host="manualSsh.host"
      :ssh-port="manualSsh.port"
      :ssh-password="manualSsh.password"
      @close="showClaudeModalSSH = false"
      @done="showClaudeModalSSH = false"
    />
  </section>
</template>

<style scoped>
.page-head-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

/* ── Tabs ── */
.tabs-bar {
  display: flex;
  gap: 4px;
  padding: 4px;
  background: var(--bg);
  border-radius: var(--radius-md);
  margin-bottom: 4px;
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 18px;
  font-size: 0.875rem;
  font-weight: 500;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s;
}

.tab-btn:hover {
  color: var(--text);
  background: var(--surface);
}

.tab-btn.active {
  background: var(--surface);
  color: var(--primary);
  border-color: var(--surface-border);
  box-shadow: var(--shadow-sm);
}

/* ── Pro token bar ── */
.pro-token-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.pro-hint {
  font-size: 0.75rem;
  color: var(--text-tertiary);
}

/* ── Panels ── */
.panel-header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel-icon {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  flex-shrink: 0;
}

.panel-header-actions {
  display: flex;
  gap: 6px;
}

/* ── Terminal ── */
.terminal-panel {
  padding-bottom: 0;
}

.terminal-panel :deep(.web-terminal) {
  margin: 0 -24px;
}

.terminal-panel :deep(.terminal-toolbar) {
  border-radius: 0;
  border-left: none;
  border-right: none;
}

.terminal-panel :deep(.terminal-container) {
  border-radius: 0 0 var(--radius-lg) var(--radius-lg);
  border-left: none;
  border-right: none;
  border-bottom: none;
}

.terminal-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 32px 20px;
  color: var(--text-tertiary);
  font-size: 0.875rem;
}

.terminal-placeholder p {
  margin: 0;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.spinning {
  animation: spin 1s linear infinite;
}
</style>
