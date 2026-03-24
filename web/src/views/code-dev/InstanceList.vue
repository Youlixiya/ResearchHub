<script setup lang="ts">
import { computed } from "vue";
import type { InstanceItem } from "../../api/modules/code-dev";
import {
  Circle,
  Cpu,
  MapPin,
  Play,
  Power,
  PowerOff,
  Terminal,
  Trash2,
} from "lucide-vue-next";

const props = defineProps<{
  instances: InstanceItem[];
  loading: boolean;
  actionLoading: Record<string, boolean>;
}>();

const emit = defineEmits<{
  "power-on": [uuid: string];
  "power-off": [uuid: string];
  release: [uuid: string];
  connect: [uuid: string];
  refresh: [];
}>();

const GPU_LABELS: Record<string, string> = {
  h800: "H800-80G",
  "pro6000-p": "PRO6000-96G",
  "v-48g": "4090-48G",
  "v-32g-p": "4080(S)-32G",
  "v-48g-350w": "3090-48G",
  "5090-p": "5090-32G",
};

function gpuLabel(specUuid: string): string {
  return GPU_LABELS[specUuid] || specUuid;
}

function statusBadgeClass(status: string): string {
  switch (status) {
    case "running":
      return "badge-accent";
    case "stopped":
    case "shutdown":
      return "badge-warning";
    case "creating":
    case "starting":
    case "stopping":
      return "badge-primary";
    case "error":
      return "badge-danger";
    default:
      return "badge-primary";
  }
}

function statusLabel(status: string): string {
  const m: Record<string, string> = {
    running: "运行中",
    stopped: "已关机",
    shutdown: "已关机",
    creating: "创建中",
    starting: "开机中",
    stopping: "关机中",
    error: "异常",
  };
  return m[status] || status;
}

function canConnect(status: string): boolean {
  return status === "running";
}

function canPowerOn(status: string): boolean {
  return status === "stopped" || status === "shutdown";
}

function canPowerOff(status: string): boolean {
  return status === "running";
}

function canRelease(status: string): boolean {
  return status === "stopped" || status === "shutdown";
}
</script>

<template>
  <div class="instance-list">
    <div v-if="loading && instances.length === 0" class="empty-state">
      <div class="skeleton" style="height: 60px; margin-bottom: 8px;"></div>
      <div class="skeleton" style="height: 60px; margin-bottom: 8px;"></div>
      <div class="skeleton" style="height: 60px;"></div>
    </div>

    <div v-else-if="instances.length === 0" class="empty-state">
      <Cpu :size="40" class="empty-state-icon" />
      <h3>暂无实例</h3>
      <p>点击上方按钮创建新的 AutoDL 实例</p>
    </div>

    <ul v-else class="list">
      <li v-for="inst in instances" :key="inst.uuid" class="list-item inst-row">
        <div class="inst-info">
          <div class="inst-name">
            <span class="inst-uuid">{{ inst.uuid }}</span>
            <span v-if="inst.name" class="inst-label">{{ inst.name }}</span>
          </div>
          <div class="inst-meta">
            <span class="meta-item">
              <Cpu :size="12" />
              {{ gpuLabel(inst.gpu_spec_uuid) }} x{{ inst.req_gpu_amount }}
            </span>
            <span v-if="inst.region_name" class="meta-item">
              <MapPin :size="12" />
              {{ inst.region_name }}
            </span>
          </div>
        </div>

        <div class="inst-actions">
          <span :class="['badge', statusBadgeClass(inst.status)]">
            <Circle :size="6" style="fill: currentColor;" />
            {{ statusLabel(inst.status) }}
          </span>

          <button
            v-if="canConnect(inst.status)"
            class="btn btn-primary btn-sm"
            :disabled="actionLoading[inst.uuid]"
            @click="emit('connect', inst.uuid)"
          >
            <Terminal :size="12" /> 连接
          </button>

          <button
            v-if="canPowerOn(inst.status)"
            class="btn btn-accent btn-sm"
            :disabled="actionLoading[inst.uuid]"
            @click="emit('power-on', inst.uuid)"
          >
            <Play :size="12" /> 开机
          </button>

          <button
            v-if="canPowerOff(inst.status)"
            class="btn btn-secondary btn-sm"
            :disabled="actionLoading[inst.uuid]"
            @click="emit('power-off', inst.uuid)"
          >
            <PowerOff :size="12" /> 关机
          </button>

          <button
            v-if="canRelease(inst.status)"
            class="btn btn-danger btn-sm"
            :disabled="actionLoading[inst.uuid]"
            @click="emit('release', inst.uuid)"
          >
            <Trash2 :size="12" /> 释放
          </button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.inst-row {
  flex-wrap: wrap;
}

.inst-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.inst-name {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.inst-uuid {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text);
  font-family: "JetBrains Mono", "Fira Code", monospace;
}

.inst-label {
  font-size: 0.75rem;
  color: var(--text-secondary);
  background: var(--bg);
  padding: 1px 6px;
  border-radius: 4px;
}

.inst-meta {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  color: var(--text-tertiary);
}

.inst-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
</style>
