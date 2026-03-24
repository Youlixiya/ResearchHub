<script setup lang="ts">
import { ref } from "vue";
import { saveToken, getTokenStatus, deleteToken } from "../../api/modules/code-dev";
import { Key, Trash2, X } from "lucide-vue-next";

const emit = defineEmits<{ close: []; saved: [] }>();

const token = ref("");
const loading = ref(false);
const error = ref("");
const currentStatus = ref<{ configured: boolean; masked_token: string | null } | null>(null);

async function loadStatus() {
  try {
    currentStatus.value = await getTokenStatus();
  } catch {
    currentStatus.value = null;
  }
}

async function handleSave() {
  if (!token.value.trim()) return;
  loading.value = true;
  error.value = "";
  try {
    await saveToken(token.value.trim());
    token.value = "";
    await loadStatus();
    emit("saved");
  } catch (e: any) {
    error.value = e.response?.data?.detail || "保存失败";
  } finally {
    loading.value = false;
  }
}

async function handleDelete() {
  loading.value = true;
  error.value = "";
  try {
    await deleteToken();
    currentStatus.value = { configured: false, masked_token: null };
    emit("saved");
  } catch (e: any) {
    error.value = e.response?.data?.detail || "删除失败";
  } finally {
    loading.value = false;
  }
}

loadStatus();
</script>

<template>
  <div class="overlay" @click.self="emit('close')">
    <div class="modal" style="width: 480px;">
      <div class="modal-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <Key :size="18" style="color: var(--primary);" />
          <h3 style="margin: 0; font-size: 1rem;">配置 AutoDL Token</h3>
        </div>
        <button class="btn btn-ghost btn-icon" @click="emit('close')">
          <X :size="16" />
        </button>
      </div>
      <div class="modal-body" style="display: grid; gap: 16px;">
        <p class="status">
          在 <a href="https://www.autodl.com/console/center/settings/token" target="_blank">AutoDL 控制台</a>
          获取开发者 Token，用于管理 GPU 实例。
        </p>

        <div v-if="currentStatus?.configured" class="token-current">
          <span class="badge badge-accent">已配置</span>
          <code>{{ currentStatus.masked_token }}</code>
          <button class="btn btn-danger btn-sm" :disabled="loading" @click="handleDelete">
            <Trash2 :size="12" /> 删除
          </button>
        </div>
        <div v-else class="token-current">
          <span class="badge badge-warning">未配置</span>
        </div>

        <div class="field">
          <label>{{ currentStatus?.configured ? '更新 Token' : '输入 Token' }}</label>
          <input
            v-model="token"
            class="input"
            type="password"
            placeholder="粘贴你的 AutoDL 开发者 Token"
            @keyup.enter="handleSave"
          />
        </div>

        <p v-if="error" class="status status-error">{{ error }}</p>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" @click="emit('close')">取消</button>
        <button class="btn btn-primary" :disabled="loading || !token.trim()" @click="handleSave">
          {{ loading ? '保存中...' : '保存 Token' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.token-current {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  background: var(--bg);
  border-radius: var(--radius-md);
  border: 1px solid var(--surface-border);
}

.token-current code {
  font-size: 0.8125rem;
  color: var(--text-secondary);
  flex: 1;
}
</style>
