<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { setupClaude } from "../../api/modules/code-dev";
import type { ClaudeSetupParams } from "../../api/modules/code-dev";
import { Bot, X } from "lucide-vue-next";

const props = defineProps<{
  instanceUuid?: string;
  sshHost?: string;
  sshPort?: number;
  sshPassword?: string;
}>();

const emit = defineEmits<{ close: []; done: [] }>();

interface ProviderPreset {
  id: string;
  label: string;
  providerType: "anthropic" | "openai";
  baseUrl: string;
  modelDefault: string;
  keyPlaceholder: string;
  needsProxy: boolean;
  docUrl: string;
}

const PROVIDERS: ProviderPreset[] = [
  {
    id: "minimax",
    label: "MiniMax",
    providerType: "anthropic",
    baseUrl: "https://api.minimaxi.com/anthropic",
    modelDefault: "MiniMax-M2.7",
    keyPlaceholder: "MiniMax API Key",
    needsProxy: false,
    docUrl: "https://platform.minimaxi.com/docs/guides/text-ai-coding-tools",
  },
  {
    id: "deepseek",
    label: "DeepSeek",
    providerType: "openai",
    baseUrl: "https://api.deepseek.com",
    modelDefault: "deepseek-chat",
    keyPlaceholder: "DeepSeek API Key",
    needsProxy: false,
    docUrl: "",
  },
  {
    id: "zhipu",
    label: "智谱 GLM",
    providerType: "openai",
    baseUrl: "https://open.bigmodel.cn/api/paas/v4",
    modelDefault: "glm-4-plus",
    keyPlaceholder: "智谱 API Key",
    needsProxy: false,
    docUrl: "",
  },
  {
    id: "qwen",
    label: "通义千问",
    providerType: "openai",
    baseUrl: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    modelDefault: "qwen-plus",
    keyPlaceholder: "DashScope API Key",
    needsProxy: false,
    docUrl: "",
  },
  {
    id: "anthropic",
    label: "Anthropic",
    providerType: "anthropic",
    baseUrl: "https://api.anthropic.com",
    modelDefault: "",
    keyPlaceholder: "sk-ant-...",
    needsProxy: true,
    docUrl: "",
  },
  {
    id: "openrouter",
    label: "OpenRouter",
    providerType: "openai",
    baseUrl: "https://openrouter.ai/api/v1",
    modelDefault: "",
    keyPlaceholder: "sk-or-...",
    needsProxy: true,
    docUrl: "",
  },
  {
    id: "custom",
    label: "自定义",
    providerType: "openai",
    baseUrl: "",
    modelDefault: "",
    keyPlaceholder: "API Key",
    needsProxy: false,
    docUrl: "",
  },
];

const selectedProviderId = ref("minimax");
const apiKey = ref("");
const baseUrl = ref("https://api.minimaxi.com/anthropic");
const model = ref("MiniMax-M2.7");
const httpProxy = ref("");

const loading = ref(false);
const error = ref("");
const result = ref<{ success: boolean; message: string; output: string } | null>(null);

const currentProvider = computed(() =>
  PROVIDERS.find((p) => p.id === selectedProviderId.value)!
);

const targetLabel = props.sshHost
  ? `${props.sshHost}:${props.sshPort || 22}`
  : props.instanceUuid || "unknown";

watch(selectedProviderId, (id) => {
  const p = PROVIDERS.find((pr) => pr.id === id)!;
  baseUrl.value = p.baseUrl;
  model.value = p.modelDefault;
  apiKey.value = "";
});

async function handleSetup() {
  if (!apiKey.value.trim()) {
    error.value = "请输入 API Key";
    return;
  }
  if (!baseUrl.value.trim()) {
    error.value = "请输入 Base URL";
    return;
  }

  loading.value = true;
  error.value = "";
  result.value = null;

  const p = currentProvider.value;
  const params: ClaudeSetupParams = {
    provider_type: p.providerType,
    api_key: apiKey.value.trim(),
    base_url: baseUrl.value.trim(),
    model: model.value.trim(),
    http_proxy: httpProxy.value.trim(),
    ssh_host: props.sshHost,
    ssh_port: props.sshPort,
    ssh_password: props.sshPassword,
  };

  try {
    const uuid = props.instanceUuid || "manual";
    result.value = await setupClaude(uuid, params);
  } catch (e: any) {
    error.value = e.response?.data?.detail || "安装失败";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="overlay" @click.self="emit('close')">
    <div class="modal" style="width: 620px; max-height: 90vh; overflow-y: auto;">
      <div class="modal-header">
        <div style="display: flex; align-items: center; gap: 8px;">
          <Bot :size="18" style="color: var(--primary);" />
          <h3 style="margin: 0; font-size: 1rem;">部署 Claude Code</h3>
        </div>
        <button class="btn btn-ghost btn-icon" @click="emit('close')">
          <X :size="16" />
        </button>
      </div>
      <div class="modal-body" style="display: grid; gap: 14px;">
        <p class="status">
          在 <code>{{ targetLabel }}</code> 上安装 Claude Code 并写入配置文件。
          已安装过则只更新配置。
        </p>

        <!-- Provider selector -->
        <div class="field">
          <label>AI 平台 <span class="field-hint">国内推荐 MiniMax / DeepSeek</span></label>
          <div class="provider-grid">
            <button
              v-for="p in PROVIDERS"
              :key="p.id"
              :class="['provider-chip', { active: selectedProviderId === p.id }]"
              @click="selectedProviderId = p.id"
            >
              {{ p.label }}
            </button>
          </div>
        </div>

        <!-- Key + URL -->
        <div class="field">
          <label>
            API Key <span style="color: var(--danger);">*</span>
            <a
              v-if="currentProvider.docUrl"
              :href="currentProvider.docUrl"
              target="_blank"
              class="field-link"
            >查看官方文档</a>
          </label>
          <input
            v-model="apiKey"
            class="input"
            type="password"
            :placeholder="currentProvider.keyPlaceholder"
          />
        </div>

        <div class="grid-2">
          <div class="field">
            <label>Base URL</label>
            <input v-model="baseUrl" class="input" :placeholder="currentProvider.baseUrl || 'https://...'" />
          </div>
          <div class="field">
            <label>模型</label>
            <input v-model="model" class="input" :placeholder="currentProvider.modelDefault || '模型名称'" />
          </div>
        </div>

        <!-- Proxy for overseas providers -->
        <div v-if="currentProvider.needsProxy" class="field">
          <label>HTTP 代理 <span class="field-hint">海外平台需要代理</span></label>
          <input
            v-model="httpProxy"
            class="input"
            placeholder="如 http://127.0.0.1:7890（留空则不用）"
          />
        </div>

        <!-- Provider hints -->
        <div class="provider-hint">
          <template v-if="currentProvider.providerType === 'anthropic'">
            通过 <code>ANTHROPIC_BASE_URL</code> + <code>ANTHROPIC_AUTH_TOKEN</code>
            写入 <code>~/.claude/settings.json</code>，
            同时写入 <code>~/.claude.json</code> 跳过 onboarding。
          </template>
          <template v-else>
            通过 <code>OPENAI_API_KEY</code> + <code>OPENAI_BASE_URL</code>
            写入 <code>~/.claude/settings.json</code>，
            运行时使用 <code>claude --model openai/{{ model || '模型名' }}</code>。
          </template>
        </div>

        <div v-if="currentProvider.id === 'anthropic' && !httpProxy" class="provider-hint warn">
          国内 AutoDL 机器无法直接访问 api.anthropic.com，请配置代理或选择国内平台。
        </div>

        <p v-if="error" class="status status-error">{{ error }}</p>

        <div v-if="result" class="setup-result" :class="result.success ? 'result-ok' : 'result-fail'">
          <p><strong>{{ result.message }}</strong></p>
          <pre v-if="result.output" class="code-block" style="max-height: 160px; overflow-y: auto; font-size: 0.7rem;">{{ result.output }}</pre>
        </div>

        <div v-if="loading" class="setup-progress">
          <div class="progress-bar">
            <div class="progress-fill" style="width: 100%; animation: shimmer 1.5s ease-in-out infinite;"></div>
          </div>
          <p class="status" style="margin-top: 8px;">正在远程安装配置，可能需要几分钟...</p>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" @click="emit('close')">关闭</button>
        <button class="btn btn-primary" :disabled="loading" @click="handleSetup">
          {{ loading ? '安装中...' : '开始安装' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.field-hint {
  font-size: 0.6875rem;
  color: var(--text-tertiary);
  font-weight: 400;
  margin-left: 4px;
}

.field-link {
  font-size: 0.6875rem;
  margin-left: 6px;
  color: var(--primary);
  text-decoration: none;
}

.field-link:hover {
  text-decoration: underline;
}

.provider-grid {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.provider-chip {
  padding: 6px 14px;
  font-size: 0.8125rem;
  font-weight: 500;
  border: 1px solid var(--surface-border);
  border-radius: 20px;
  background: var(--bg);
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.15s;
}

.provider-chip:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.provider-chip.active {
  background: var(--primary);
  border-color: var(--primary);
  color: #fff;
}

.provider-hint {
  font-size: 0.75rem;
  color: var(--text-tertiary);
  margin: 0;
  padding: 10px 12px;
  background: var(--bg);
  border-radius: var(--radius-md);
  border: 1px solid var(--surface-border);
  line-height: 1.6;
}

.provider-hint.warn {
  background: #FFF7ED;
  border-color: #FDBA74;
  color: #9A3412;
}

.provider-hint code {
  font-size: 0.6875rem;
  background: rgba(0, 0, 0, 0.06);
  padding: 1px 4px;
  border-radius: 3px;
}

.setup-result {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid;
}

.result-ok {
  background: var(--accent-light);
  border-color: rgba(16, 185, 129, 0.3);
  color: #065F46;
}

.result-fail {
  background: var(--danger-light);
  border-color: rgba(239, 68, 68, 0.3);
  color: #991B1B;
}

.setup-result p {
  margin: 0 0 8px;
  font-size: 0.875rem;
}

.setup-result pre {
  margin-top: 8px;
}

.setup-progress {
  padding: 12px;
  background: var(--bg);
  border-radius: var(--radius-md);
}
</style>
