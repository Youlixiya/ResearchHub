<script setup lang="ts">
import { onMounted, ref } from "vue";
import { Bookmark, Plug, Save, Trash2 } from "lucide-vue-next";

export interface SSHProfile {
  label: string;
  host: string;
  port: number;
  password: string;
}

const emit = defineEmits<{
  connect: [profile: SSHProfile];
}>();

const STORAGE_KEY = "researchhub:ssh-profiles";

const profiles = ref<SSHProfile[]>([]);
const form = ref<SSHProfile>({ label: "", host: "", port: 22, password: "" });
const showPassword = ref(false);

function loadProfiles() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) profiles.value = JSON.parse(raw);
  } catch {
    profiles.value = [];
  }
}

function saveProfiles() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(profiles.value));
}

function handleSaveProfile() {
  if (!form.value.host.trim()) return;
  const label = form.value.label.trim() || `${form.value.host}:${form.value.port}`;
  const existing = profiles.value.findIndex(
    (p) => p.host === form.value.host && p.port === form.value.port
  );
  const entry: SSHProfile = { ...form.value, label };
  if (existing >= 0) {
    profiles.value[existing] = entry;
  } else {
    profiles.value.push(entry);
  }
  saveProfiles();
}

function handleDeleteProfile(idx: number) {
  profiles.value.splice(idx, 1);
  saveProfiles();
}

function handleSelectProfile(p: SSHProfile) {
  form.value = { ...p };
}

function handleConnect() {
  if (!form.value.host.trim() || !form.value.password) return;
  emit("connect", { ...form.value });
}

onMounted(() => {
  loadProfiles();
  if (profiles.value.length > 0) {
    form.value = { ...profiles.value[0] };
  }
});
</script>

<template>
  <div class="ssh-connect-panel">
    <!-- Saved profiles -->
    <div v-if="profiles.length > 0" class="saved-profiles">
      <span class="saved-label"><Bookmark :size="12" /> 已保存的连接</span>
      <div class="profile-chips">
        <button
          v-for="(p, idx) in profiles"
          :key="idx"
          class="profile-chip"
          :class="{ active: form.host === p.host && form.port === p.port }"
          @click="handleSelectProfile(p)"
        >
          <span>{{ p.label }}</span>
          <span
            class="chip-delete"
            @click.stop="handleDeleteProfile(idx)"
          >
            <Trash2 :size="10" />
          </span>
        </button>
      </div>
    </div>

    <!-- Form -->
    <div class="ssh-form">
      <div class="form-row">
        <div class="field" style="flex: 2;">
          <label>SSH 主机</label>
          <input
            v-model="form.host"
            class="input"
            placeholder="如 connect.westb.seetacloud.com"
            @keyup.enter="handleConnect"
          />
        </div>
        <div class="field" style="flex: 0 0 90px;">
          <label>端口</label>
          <input
            v-model.number="form.port"
            class="input"
            type="number"
            placeholder="22"
            @keyup.enter="handleConnect"
          />
        </div>
      </div>

      <div class="form-row">
        <div class="field" style="flex: 1;">
          <label>密码</label>
          <div class="input-group">
            <input
              v-model="form.password"
              class="input"
              :type="showPassword ? 'text' : 'password'"
              placeholder="root 密码"
              @keyup.enter="handleConnect"
            />
            <button
              class="btn btn-ghost btn-sm toggle-pw"
              @click="showPassword = !showPassword"
            >
              {{ showPassword ? '隐藏' : '显示' }}
            </button>
          </div>
        </div>
        <div class="field" style="flex: 0 0 140px;">
          <label>备注名称</label>
          <input
            v-model="form.label"
            class="input"
            placeholder="可选"
            @keyup.enter="handleConnect"
          />
        </div>
      </div>

      <div class="form-actions">
        <button
          class="btn btn-secondary btn-sm"
          :disabled="!form.host.trim()"
          @click="handleSaveProfile"
        >
          <Save :size="12" /> 保存连接
        </button>
        <button
          class="btn btn-primary"
          :disabled="!form.host.trim() || !form.password"
          @click="handleConnect"
        >
          <Plug :size="14" /> 连接终端
        </button>
      </div>
    </div>

    <p class="ssh-hint">
      在 <a href="https://www.autodl.com/console/instance/list" target="_blank">AutoDL 控制台</a>
      的实例列表中，点击实例的「SSH指令」可获取主机、端口和密码。
    </p>
  </div>
</template>

<style scoped>
.ssh-connect-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.saved-profiles {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.saved-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  color: var(--text-tertiary);
  font-weight: 500;
}

.profile-chips {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.profile-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: var(--bg);
  border: 1px solid var(--surface-border);
  border-radius: 16px;
  font-size: 0.75rem;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s;
}

.profile-chip:hover,
.profile-chip.active {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
}

.chip-delete {
  display: inline-flex;
  align-items: center;
  opacity: 0.4;
  transition: opacity 0.15s;
}

.chip-delete:hover {
  opacity: 1;
  color: var(--danger);
}

.ssh-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.form-row {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}

.input-group {
  display: flex;
  gap: 4px;
}

.input-group .input {
  flex: 1;
}

.toggle-pw {
  flex-shrink: 0;
  font-size: 0.6875rem;
  white-space: nowrap;
}

.form-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 4px;
}

.ssh-hint {
  font-size: 0.75rem;
  color: var(--text-tertiary);
  margin: 0;
}

.ssh-hint a {
  color: var(--primary);
}
</style>
