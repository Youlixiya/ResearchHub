<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import {
  BookOpen,
  BotMessageSquare,
  Brain,
  Check,
  ChevronDown,
  ChevronRight,
  FileEdit,
  Globe,
  Loader2,
  MessageSquare,
  Plus,
  Send,
  Settings2,
  Trash2,
  Wrench,
  X,
} from "lucide-vue-next";
import { marked } from "marked";
import {
  deleteAgentConversation,
  deleteAgentMemory,
  getAgentConversation,
  getPaperAgentPreferences,
  listAgentConversations,
  listAgentMemories,
  patchPaperAgentPreferences,
  streamAgentChat,
  type AgentConversation,
  type AgentMemory,
  type AgentStreamHandlers,
  type PaperAgentPreferences,
} from "../api/modules/paper-agent";
import { listLlmChatModels } from "../api/modules/llm-models";
import { listProjects, type LiteratureProject } from "../api/modules/literature";

const props = defineProps<{
  projectId: number;
}>();

const emit = defineEmits<{
  (e: "file-changed", filename: string, action: string): void;
  (e: "compile-finished", payload: { success: boolean }): void;
  (e: "close"): void;
}>();

/* ── State ── */

const conversations = ref<AgentConversation[]>([]);
const activeConvId = ref<number | null>(null);
const inputText = ref("");
const sending = ref(false);
const showMemories = ref(false);
const memories = ref<AgentMemory[]>([]);
const showModelSelect = ref(false);
const selectedModel = ref(localStorage.getItem("paper_agent_model") || "");
const chatModels = ref<string[]>([]);

const literatureProjects = ref<LiteratureProject[]>([]);
const agentPrefs = ref<PaperAgentPreferences | null>(null);
/** 空字符串表示本次对话跟随账户默认文献库；非空为临时指定 project id */
const literatureChoice = ref("");

const defaultLiteratureLabel = computed(() => {
  const p = agentPrefs.value;
  if (!p?.default_literature_project_id) {
    return "账户默认（未设置文献库）";
  }
  const name =
    p.default_literature_project_name ||
    `项目 #${p.default_literature_project_id}`;
  return `账户默认（${name}）`;
});

async function loadAgentLiteratureContext() {
  try {
    const [prefs, lit] = await Promise.all([
      getPaperAgentPreferences(),
      listProjects(),
    ]);
    agentPrefs.value = prefs;
    literatureProjects.value = lit;
  } catch {
    /* ignore */
  }
}

async function saveDefaultLiterature() {
  if (literatureChoice.value === "") return;
  const id = Number(literatureChoice.value);
  if (!Number.isFinite(id)) return;
  try {
    agentPrefs.value = await patchPaperAgentPreferences({
      default_literature_project_id: id,
    });
  } catch {
    /* ignore */
  }
}

async function loadChatModels() {
  try {
    const rows = await listLlmChatModels();
    chatModels.value = rows.map((r) => r.model_id);
  } catch {
    chatModels.value = [];
  }
}

interface ChatItem {
  type: "user" | "thought" | "tool_call" | "tool_result" | "file_changed" | "memory_saved" | "answer" | "step" | "error" | "memory_updated";
  content: string;
  step?: number;
  /** 仅 type=step：是否仍显示「思考中」转圈；收到 thought/tool/token 后置为 false */
  stepSpinner?: boolean;
  tool?: string;
  args?: string;
  filename?: string;
  action?: string;
  category?: string;
  collapsed?: boolean;
  count?: number;
}

const chatItems = ref<ChatItem[]>([]);
const streamingAnswer = ref("");
const isStreaming = ref(false);

const chatContainer = ref<HTMLElement | null>(null);
let scrollRaf = 0;

/** 刷新页面后恢复当前论文项目下上次打开的会话 */
const LAST_CONV_STORAGE_PREFIX = "paper_agent_last_conversation_v1:";

function lastConversationStorageKey(projectId: number): string {
  return `${LAST_CONV_STORAGE_PREFIX}${projectId}`;
}

function persistLastConversationId(projectId: number, conversationId: number | null) {
  const key = lastConversationStorageKey(projectId);
  if (conversationId == null) {
    localStorage.removeItem(key);
  } else {
    localStorage.setItem(key, String(conversationId));
  }
}

/** 仅清空界面，不改动 localStorage（用于切换论文项目后再尝试恢复该项目上次的会话） */
function resetChatUi() {
  activeConvId.value = null;
  chatItems.value = [];
  streamingAnswer.value = "";
}

async function tryRestoreLastConversation() {
  const raw = localStorage.getItem(lastConversationStorageKey(props.projectId));
  if (!raw) return;
  const id = Number(raw);
  if (!Number.isFinite(id)) return;
  if (!conversations.value.some((c) => c.id === id)) return;
  await loadConversation(id);
}

/* ── Computed ── */

const currentConv = computed(() =>
  conversations.value.find((c) => c.id === activeConvId.value) ?? null
);

const renderedAnswer = computed(() => {
  if (!streamingAnswer.value) return "";
  return marked.parse(streamingAnswer.value) as string;
});

const memoryCategories = ["preference", "context", "knowledge", "decision", "summary"];

const memoriesByCategory = computed(() => {
  const map: Record<string, AgentMemory[]> = {};
  for (const cat of memoryCategories) map[cat] = [];
  for (const m of memories.value) {
    if (!map[m.category]) map[m.category] = [];
    map[m.category].push(m);
  }
  return map;
});

const categoryLabels: Record<string, string> = {
  preference: "用户偏好",
  context: "项目上下文",
  knowledge: "领域知识",
  decision: "设计决策",
  summary: "对话摘要",
};

/* ── Methods ── */

async function fetchConversations() {
  try {
    conversations.value = await listAgentConversations(props.projectId);
  } catch { /* ignore */ }
}

async function fetchMemories() {
  try {
    memories.value = await listAgentMemories(props.projectId);
  } catch { /* ignore */ }
}

async function loadConversation(convId: number) {
  activeConvId.value = convId;
  chatItems.value = [];
  streamingAnswer.value = "";
  try {
    const detail = await getAgentConversation(props.projectId, convId);
    for (const msg of detail.messages) {
      if (msg.role === "user") {
        chatItems.value.push({ type: "user", content: msg.content });
      } else if (msg.role === "assistant") {
        if (msg.tool_calls_json && msg.tool_calls_json !== "[]") {
          try {
            const trace = JSON.parse(msg.tool_calls_json);
            for (const step of trace) {
              if (step.thought) {
                chatItems.value.push({ type: "thought", content: step.thought, step: step.step, collapsed: true });
              }
              if (step.action) {
                chatItems.value.push({ type: "tool_call", content: "", tool: step.action, args: step.action_input, step: step.step, collapsed: true });
                chatItems.value.push({ type: "tool_result", content: step.result || "", tool: step.action, step: step.step, collapsed: true });
              }
            }
          } catch { /* ignore parse errors */ }
        }
        if (msg.content) {
          chatItems.value.push({ type: "answer", content: msg.content });
        }
      }
    }
    scrollToBottom();
    persistLastConversationId(props.projectId, convId);
  } catch { /* ignore */ }
}

function startNewConversation() {
  resetChatUi();
  persistLastConversationId(props.projectId, null);
}

async function handleDeleteConversation(convId: number) {
  if (!confirm("确定删除此对话？")) return;
  try {
    await deleteAgentConversation(props.projectId, convId);
    const stored = localStorage.getItem(lastConversationStorageKey(props.projectId));
    if (stored === String(convId)) {
      persistLastConversationId(props.projectId, null);
    }
    if (activeConvId.value === convId) startNewConversation();
    await fetchConversations();
  } catch { /* ignore */ }
}

async function handleDeleteMemory(memoryId: number) {
  try {
    await deleteAgentMemory(props.projectId, memoryId);
    memories.value = memories.value.filter((m) => m.id !== memoryId);
  } catch { /* ignore */ }
}

async function sendMessage() {
  const query = inputText.value.trim();
  if (!query || sending.value) return;

  inputText.value = "";
  sending.value = true;
  isStreaming.value = true;
  streamingAnswer.value = "";

  chatItems.value.push({ type: "user", content: query });
  scrollToBottom();

  const handlers: AgentStreamHandlers = {
    onMeta(e) {
      activeConvId.value = e.conversation_id;
      persistLastConversationId(props.projectId, e.conversation_id);
    },
    onStep(e) {
      chatItems.value.push({
        type: "step",
        content: e.message,
        step: e.step,
        stepSpinner: true,
      });
      scrollToBottom();
    },
    onThought(e) {
      finalizeStepBanner(e.step);
      chatItems.value.push({ type: "thought", content: e.thought, step: e.step, collapsed: false });
      scrollToBottom();
    },
    onToolCall(e) {
      finalizeStepBanner(e.step);
      chatItems.value.push({ type: "tool_call", content: "", tool: e.tool, args: e.args, step: e.step, collapsed: false });
      scrollToBottom();
    },
    onToolResult(e) {
      chatItems.value.push({ type: "tool_result", content: e.result, tool: e.tool, step: e.step, collapsed: true });
      scrollToBottom();
    },
    onFileChanged(e) {
      chatItems.value.push({ type: "file_changed", content: "", filename: e.filename, action: e.action });
      emit("file-changed", e.filename, e.action);
      scrollToBottom();
    },
    onMemorySaved(e) {
      chatItems.value.push({ type: "memory_saved", content: e.content, category: e.category });
      scrollToBottom();
    },
    onToken(token) {
      finalizeLatestPendingStepBanner();
      streamingAnswer.value += token;
      scrollToBottomSoon();
    },
    onDone(e) {
      finalizeAllStepBanners();
      chatItems.value.push({ type: "answer", content: e.answer });
      streamingAnswer.value = "";
      isStreaming.value = false;
      sending.value = false;
      fetchConversations();
      scrollToBottom();
    },
    onMemoryUpdated(e) {
      chatItems.value.push({ type: "memory_updated", content: `提取了 ${e.extracted_count} 条记忆`, count: e.extracted_count });
      fetchMemories();
      scrollToBottom();
    },
    onCompileDone(e) {
      emit("compile-finished", { success: e.success });
    },
    onError(message) {
      finalizeAllStepBanners();
      chatItems.value.push({ type: "error", content: message });
      streamingAnswer.value = "";
      isStreaming.value = false;
      sending.value = false;
      scrollToBottom();
    },
  };

  try {
    const litOverride =
      literatureChoice.value === ""
        ? undefined
        : Number(literatureChoice.value);
    await streamAgentChat(
      props.projectId,
      query,
      activeConvId.value ?? undefined,
      handlers,
      {
        llmModel: selectedModel.value || undefined,
        literatureProjectId:
          litOverride !== undefined && Number.isFinite(litOverride)
            ? litOverride
            : undefined,
      }
    );
  } catch (err: any) {
    finalizeAllStepBanners();
    chatItems.value.push({ type: "error", content: err?.message || "请求失败" });
    streamingAnswer.value = "";
    isStreaming.value = false;
    sending.value = false;
  } finally {
    // 若未收到 done/error（网络截断、SSE 解析失败），避免输入区与转圈一直卡住
    if (sending.value) {
      finalizeAllStepBanners();
      sending.value = false;
      isStreaming.value = false;
      const tail = streamingAnswer.value.trim();
      streamingAnswer.value = "";
      if (tail) {
        chatItems.value.push({ type: "answer", content: tail });
      } else {
        chatItems.value.push({
          type: "error",
          content: "流式响应已结束，但未收到完成信号。请重试或缩短单次请求。",
        });
      }
      fetchConversations();
      scrollToBottom();
    }
  }
}

function selectModel(model: string) {
  selectedModel.value = model;
  localStorage.setItem("paper_agent_model", model);
  showModelSelect.value = false;
}

function displayModelName(model: string): string {
  if (!model) return "默认模型";
  const parts = model.split("/");
  return parts[parts.length - 1];
}

function scrollToBottom() {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight;
    }
  });
}

/** 流式 token 时合并滚动，减少 layout 抖动 */
function scrollToBottomSoon() {
  if (scrollRaf) return;
  scrollRaf = requestAnimationFrame(() => {
    scrollRaf = 0;
    scrollToBottom();
  });
}

function finalizeStepBanner(stepNum: number | undefined) {
  if (stepNum == null) return;
  for (let i = chatItems.value.length - 1; i >= 0; i--) {
    const it = chatItems.value[i];
    if (it.type === "step" && it.step === stepNum && it.stepSpinner !== false) {
      it.stepSpinner = false;
      break;
    }
  }
}

/** 后端可能在输出 token 之后才发 thought；用「当前最后一条未结束的 step」收尾 */
function finalizeLatestPendingStepBanner() {
  for (let i = chatItems.value.length - 1; i >= 0; i--) {
    const it = chatItems.value[i];
    if (it.type === "step" && it.stepSpinner !== false) {
      it.stepSpinner = false;
      break;
    }
  }
}

function finalizeAllStepBanners() {
  for (const it of chatItems.value) {
    if (it.type === "step" && it.stepSpinner !== false) it.stepSpinner = false;
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.isComposing || e.keyCode === 229) return;
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
}

function toggleCollapse(item: ChatItem) {
  item.collapsed = !item.collapsed;
}

function renderMarkdown(text: string): string {
  return marked.parse(text) as string;
}

function toolIcon(tool: string) {
  switch (tool) {
    case "web_search": return Globe;
    case "search_reference_library": return BookOpen;
    case "read_file":
    case "write_file":
    case "edit_file": return FileEdit;
    case "save_memory":
    case "search_memory": return Brain;
    default: return Wrench;
  }
}

/* ── Lifecycle ── */

onMounted(async () => {
  await Promise.all([
    fetchConversations(),
    fetchMemories(),
    loadChatModels(),
    loadAgentLiteratureContext(),
  ]);
  await tryRestoreLastConversation();
});

watch(showModelSelect, (open) => {
  if (open) void loadChatModels();
});

watch(() => props.projectId, async () => {
  resetChatUi();
  await Promise.all([
    fetchConversations(),
    fetchMemories(),
    loadAgentLiteratureContext(),
  ]);
  await tryRestoreLastConversation();
});
</script>

<template>
  <div class="agent-chat">
    <!-- Header -->
    <div class="agent-header">
      <div class="agent-header-left">
        <BotMessageSquare :size="18" />
        <span class="agent-title">AI 写作助手</span>
      </div>
      <div class="agent-header-actions">
        <button class="icon-btn" title="记忆" @click="showMemories = !showMemories">
          <Brain :size="16" />
        </button>
        <button class="icon-btn" title="切换模型" @click="showModelSelect = !showModelSelect">
          <Settings2 :size="16" />
        </button>
        <button class="icon-btn" title="新建对话" @click="startNewConversation">
          <Plus :size="16" />
        </button>
        <button class="icon-btn" title="关闭" @click="$emit('close')">
          <X :size="16" />
        </button>
      </div>
    </div>

    <!-- Model Select -->
    <div v-if="showModelSelect" class="model-select-panel">
      <div class="model-select-header">
        <h4>选择模型</h4>
        <button class="icon-btn" @click="showModelSelect = false"><X :size="14" /></button>
      </div>
      <div class="model-select-body">
        <button
          class="model-option"
          :class="{ active: !selectedModel }"
          @click="selectModel('')"
        >
          <span>默认模型</span>
          <span class="model-desc">使用系统配置</span>
        </button>
        <p v-if="!chatModels.length" class="model-empty-hint">
          暂无可用对话模型。请确认后端已配置 LLM_API_KEY，并等待同步完成（启动后或定时任务）。
        </p>
        <button
          v-for="m in chatModels"
          :key="m"
          class="model-option"
          :class="{ active: selectedModel === m }"
          @click="selectModel(m)"
        >
          <span>{{ m.split('/').pop() }}</span>
          <span class="model-desc">{{ m }}</span>
        </button>
      </div>
    </div>

    <!-- Memory Panel -->
    <div v-if="showMemories" class="memory-panel">
      <div class="memory-panel-header">
        <h4>长期记忆</h4>
        <button class="icon-btn" @click="showMemories = false"><X :size="14" /></button>
      </div>
      <div class="memory-panel-body">
        <template v-for="cat in memoryCategories" :key="cat">
          <div v-if="memoriesByCategory[cat]?.length" class="memory-category">
            <h5 class="memory-cat-label">{{ categoryLabels[cat] }}</h5>
            <div v-for="mem in memoriesByCategory[cat]" :key="mem.id" class="memory-item">
              <span class="memory-content">{{ mem.content }}</span>
              <span class="memory-importance">{{ mem.importance.toFixed(1) }}</span>
              <button class="memory-delete" @click="handleDeleteMemory(mem.id)">
                <Trash2 :size="11" />
              </button>
            </div>
          </div>
        </template>
        <div v-if="!memories.length" class="memory-empty">暂无记忆</div>
      </div>
    </div>

    <!-- Conversation List -->
    <div v-if="conversations.length" class="conv-list">
      <button
        v-for="conv in conversations"
        :key="conv.id"
        class="conv-item"
        :class="{ active: activeConvId === conv.id }"
        @click="loadConversation(conv.id)"
      >
        <MessageSquare :size="13" />
        <span class="conv-title">{{ conv.title }}</span>
        <button class="conv-delete" @click.stop="handleDeleteConversation(conv.id)">
          <X :size="11" />
        </button>
      </button>
    </div>

    <!-- Chat Area -->
    <div ref="chatContainer" class="chat-body">
      <div v-if="!chatItems.length && !isStreaming" class="chat-empty">
        <BotMessageSquare :size="36" style="opacity: 0.2" />
        <p>向 AI 助手描述你的需求</p>
        <p class="chat-empty-hint">例如：帮我写 Introduction 部分 / 修改摘要更简洁 / 搜索 Transformer 相关引用</p>
      </div>

      <template v-for="(item, idx) in chatItems" :key="idx">
        <!-- User -->
        <div v-if="item.type === 'user'" class="msg msg-user">
          <div class="msg-bubble msg-user-bubble">{{ item.content }}</div>
        </div>

        <!-- Step -->
        <div v-else-if="item.type === 'step'" class="msg msg-system">
          <Loader2 v-if="item.stepSpinner !== false" :size="13" class="spin" />
          <Check v-else :size="13" class="step-done-icon" />
          <span>{{ item.content }}</span>
        </div>

        <!-- Thought -->
        <div v-else-if="item.type === 'thought'" class="msg msg-thought" @click="toggleCollapse(item)">
          <div class="thought-header">
            <ChevronDown v-if="!item.collapsed" :size="13" />
            <ChevronRight v-else :size="13" />
            <span>思考 (步骤 {{ item.step }})</span>
          </div>
          <div v-if="!item.collapsed" class="thought-body">{{ item.content }}</div>
        </div>

        <!-- Tool Call -->
        <div v-else-if="item.type === 'tool_call'" class="msg msg-tool">
          <component :is="toolIcon(item.tool || '')" :size="13" />
          <span class="tool-name">{{ item.tool }}</span>
          <span v-if="item.args" class="tool-args" @click="toggleCollapse(item)">
            {{ item.collapsed ? '(点击展开参数)' : item.args }}
          </span>
        </div>

        <!-- Tool Result -->
        <div v-else-if="item.type === 'tool_result'" class="msg msg-tool-result" @click="toggleCollapse(item)">
          <div class="tool-result-header">
            <ChevronDown v-if="!item.collapsed" :size="13" />
            <ChevronRight v-else :size="13" />
            <span>{{ item.tool }} 结果</span>
          </div>
          <pre v-if="!item.collapsed" class="tool-result-body">{{ item.content }}</pre>
        </div>

        <!-- File Changed -->
        <div v-else-if="item.type === 'file_changed'" class="msg msg-file-changed">
          <FileEdit :size="13" />
          <span>{{ item.action === 'create' ? '创建' : '更新' }}了文件: <strong>{{ item.filename }}</strong></span>
        </div>

        <!-- Memory Saved -->
        <div v-else-if="item.type === 'memory_saved'" class="msg msg-memory">
          <Brain :size="13" />
          <span class="memory-badge">{{ item.category }}</span>
          <span>{{ item.content }}</span>
        </div>

        <!-- Memory Updated -->
        <div v-else-if="item.type === 'memory_updated'" class="msg msg-memory">
          <Brain :size="13" />
          <span>{{ item.content }}</span>
        </div>

        <!-- Answer -->
        <div v-else-if="item.type === 'answer'" class="msg msg-answer">
          <div class="msg-bubble msg-answer-bubble markdown-body" v-html="renderMarkdown(item.content)"></div>
        </div>

        <!-- Error -->
        <div v-else-if="item.type === 'error'" class="msg msg-error">
          <span>{{ item.content }}</span>
        </div>
      </template>

      <!-- Streaming answer（仅在有流式正文时显示气泡下转圈；避免误触发 Answer 时空白转圈） -->
      <div v-if="isStreaming && streamingAnswer" class="msg msg-answer">
        <div class="msg-bubble msg-answer-bubble markdown-body" v-html="renderedAnswer"></div>
        <Loader2 :size="14" class="spin" style="margin-top: 4px; color: var(--primary);" />
      </div>
    </div>

    <!-- Input -->
    <div class="chat-input-wrap">
      <div class="chat-input-top">
        <select
          v-model="literatureChoice"
          class="lit-select"
          title="本次对话使用的参考文献库"
          :disabled="sending"
        >
          <option value="">{{ defaultLiteratureLabel }}</option>
          <option
            v-for="p in literatureProjects"
            :key="p.id"
            :value="String(p.id)"
          >
            {{ p.name }} (#{{ p.id }})
          </option>
        </select>
        <button
          type="button"
          class="lit-save-default-btn"
          :disabled="sending || literatureChoice === ''"
          title="将当前所选文献库保存为账户默认"
          @click="saveDefaultLiterature"
        >
          存默认
        </button>
        <button class="current-model-btn" @click="showModelSelect = !showModelSelect">
          <Settings2 :size="12" />
          {{ displayModelName(selectedModel) }}
        </button>
      </div>
      <div class="chat-input-row">
        <textarea
        v-model="inputText"
        class="chat-input"
        rows="2"
        placeholder="描述你的需求... (Enter 发送, Shift+Enter 换行)"
        :disabled="sending"
        @keydown="onKeydown"
      ></textarea>
      <button class="send-btn" :disabled="!inputText.trim() || sending" @click="sendMessage">
        <Loader2 v-if="sending" :size="16" class="spin" />
        <Send v-else :size="16" />
      </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.agent-chat {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  height: 100%;
  background: var(--bg);
  border-left: 1px solid var(--surface-border);
}

/* ─── Header ─── */
.agent-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-bottom: 1px solid var(--surface-border);
  background: var(--bg-elevated);
  flex-shrink: 0;
}

.agent-header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--primary);
}

.agent-title {
  font-weight: 700;
  font-size: 0.875rem;
  color: var(--text);
}

.agent-header-actions {
  display: flex;
  gap: 4px;
}

.icon-btn {
  width: 30px;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  transition: background var(--duration), color var(--duration);
}

.icon-btn:hover {
  background: var(--surface-hover);
  color: var(--text);
}

/* ─── Memory Panel ─── */
.memory-panel {
  border-bottom: 1px solid var(--surface-border);
  background: var(--primary-surface);
  max-height: 280px;
  overflow-y: auto;
  flex-shrink: 0;
}

.memory-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 14px;
}

.memory-panel-header h4 {
  margin: 0;
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--primary);
}

.memory-panel-body {
  padding: 0 14px 10px;
}

.memory-cat-label {
  margin: 8px 0 4px;
  font-size: 0.6875rem;
  font-weight: 700;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.memory-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 0;
  font-size: 0.75rem;
  color: var(--text-secondary);
}

.memory-content {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.memory-importance {
  flex-shrink: 0;
  font-size: 0.625rem;
  color: var(--text-tertiary);
  background: var(--surface-active);
  padding: 1px 5px;
  border-radius: 999px;
}

.memory-delete {
  flex-shrink: 0;
  border: none;
  background: none;
  color: var(--text-tertiary);
  cursor: pointer;
  padding: 2px;
  opacity: 0;
  transition: opacity var(--duration);
}

.memory-item:hover .memory-delete {
  opacity: 1;
}

.memory-delete:hover {
  color: var(--danger);
}

.memory-empty {
  font-size: 0.75rem;
  color: var(--text-tertiary);
  padding: 12px 0;
  text-align: center;
}

/* ─── Conversation List ─── */
.conv-list {
  display: flex;
  gap: 2px;
  padding: 6px 10px;
  overflow-x: auto;
  border-bottom: 1px solid var(--surface-border);
  background: var(--bg-elevated);
  flex-shrink: 0;
}

.conv-item {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border: 1px solid var(--surface-border);
  border-radius: 999px;
  background: var(--surface);
  font-size: 0.6875rem;
  font-family: inherit;
  color: var(--text-secondary);
  cursor: pointer;
  white-space: nowrap;
  max-width: 160px;
  transition: all var(--duration);
}

.conv-item:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.conv-item.active {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
  font-weight: 600;
}

.conv-title {
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-delete {
  flex-shrink: 0;
  border: none;
  background: none;
  color: var(--text-tertiary);
  cursor: pointer;
  padding: 0;
  opacity: 0;
  transition: opacity var(--duration);
}

.conv-item:hover .conv-delete {
  opacity: 1;
}

/* ─── Chat Body ─── */
.chat-body {
  flex: 1 1 0;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior: contain;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  scrollbar-gutter: stable;
}

.chat-empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: var(--text-tertiary);
  font-size: 0.8125rem;
  text-align: center;
}

.chat-empty-hint {
  font-size: 0.6875rem;
  max-width: 260px;
  line-height: 1.6;
}

/* ─── Messages ─── */
.msg {
  font-size: 0.8125rem;
  line-height: 1.6;
}

.msg-user {
  display: flex;
  justify-content: flex-end;
}

.msg-bubble {
  max-width: 85%;
  padding: 8px 14px;
  border-radius: var(--radius-lg);
  word-break: break-word;
}

.msg-user-bubble {
  background: var(--primary);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.msg-answer-bubble {
  background: var(--bg-elevated);
  border: 1px solid var(--surface-border);
  border-bottom-left-radius: 4px;
  color: var(--text);
}

.msg-answer-bubble :deep(p) {
  margin: 0.3em 0;
}

.msg-answer-bubble :deep(pre) {
  background: #1E293B;
  color: #E2E8F0;
  padding: 10px 14px;
  border-radius: var(--radius-sm);
  overflow-x: auto;
  font-size: 0.75rem;
}

.msg-answer-bubble :deep(code) {
  font-size: 0.8em;
  background: var(--surface-active);
  padding: 1px 4px;
  border-radius: 3px;
}

.msg-answer-bubble :deep(pre code) {
  background: none;
  padding: 0;
}

.msg-system {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--text-tertiary);
  font-size: 0.75rem;
}

.step-done-icon {
  color: var(--accent, #059669);
  flex-shrink: 0;
}

.msg-thought {
  background: var(--surface-hover);
  border-radius: var(--radius-md);
  padding: 6px 10px;
  cursor: pointer;
  transition: background var(--duration);
}

.msg-thought:hover {
  background: var(--surface-active);
}

.thought-header {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.thought-body {
  margin-top: 4px;
  font-size: 0.75rem;
  color: var(--text-secondary);
  white-space: pre-wrap;
}

.msg-tool {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: var(--info-light);
  border-radius: var(--radius-md);
  font-size: 0.75rem;
  color: var(--info);
}

.tool-name {
  font-weight: 700;
}

.tool-args {
  color: var(--text-secondary);
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 200px;
}

.msg-tool-result {
  background: var(--surface-hover);
  border-radius: var(--radius-md);
  padding: 6px 10px;
  cursor: pointer;
}

.tool-result-header {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-secondary);
}

.tool-result-body {
  margin: 4px 0 0;
  font-size: 0.6875rem;
  color: var(--text-secondary);
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 200px;
  overflow-y: auto;
  background: var(--bg);
  padding: 8px;
  border-radius: var(--radius-sm);
}

.msg-file-changed {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: var(--accent-light);
  border-radius: var(--radius-md);
  font-size: 0.75rem;
  color: #059669;
}

.msg-memory {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  background: #F3E8FF;
  border-radius: var(--radius-md);
  font-size: 0.75rem;
  color: #7C3AED;
}

.memory-badge {
  font-size: 0.625rem;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 999px;
  background: #DDD6FE;
  color: #6D28D9;
}

.msg-error {
  padding: 6px 10px;
  background: var(--danger-light);
  border-radius: var(--radius-md);
  font-size: 0.75rem;
  color: var(--danger);
}

/* ─── Input ─── */
.chat-input-wrap {
  display: flex;
  flex-direction: column;
  gap: 0;
  padding: 10px 14px;
  border-top: 1px solid var(--surface-border);
  background: var(--bg-elevated);
  flex-shrink: 0;
}

.chat-input-top {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}

.lit-select {
  flex: 1 1 120px;
  min-width: 0;
  max-width: 200px;
  font-size: 0.7rem;
  padding: 3px 6px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--surface-border);
  background: var(--surface);
  color: var(--text-secondary);
}

.lit-save-default-btn {
  border: none;
  background: var(--surface);
  color: var(--text-secondary);
  font-size: 0.65rem;
  padding: 3px 8px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  white-space: nowrap;
}

.lit-save-default-btn:hover:not(:disabled) {
  background: var(--surface-hover);
  color: var(--text);
}

.lit-save-default-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.current-model-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: var(--surface);
  color: var(--text-secondary);
  font-size: 0.7rem;
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition: all var(--duration);
}

.current-model-btn:hover {
  background: var(--surface-hover);
  color: var(--text);
}

.chat-input-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}

.chat-input {
  flex: 1;
  border: 1px solid var(--surface-border);
  border-radius: var(--radius-md);
  padding: 8px 12px;
  font-size: 0.8125rem;
  font-family: inherit;
  line-height: 1.5;
  color: var(--text);
  background: var(--surface);
  resize: none;
  outline: none;
  transition: border-color var(--duration);
}

.chat-input:focus {
  border-color: var(--primary);
}

.send-btn {
  width: 36px;
  height: 36px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: var(--radius-md);
  background: var(--primary);
  color: #fff;
  cursor: pointer;
  flex-shrink: 0;
  transition: background var(--duration);
}

.send-btn:hover:not(:disabled) {
  background: var(--primary-hover);
}

.send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* ─── Model Select Panel ─── */
.model-select-panel {
  border-top: 1px solid var(--surface-border);
  background: var(--bg-elevated);
  flex-shrink: 0;
  max-height: 280px;
  display: flex;
  flex-direction: column;
}

.model-select-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 14px;
  border-bottom: 1px solid var(--surface-border);
}

.model-select-header h4 {
  margin: 0;
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text);
}

.model-select-body {
  overflow-y: auto;
  padding: 6px 8px;
}

.model-empty-hint {
  margin: 0 8px 8px;
  font-size: 0.75rem;
  color: var(--text-muted, #888);
  line-height: 1.4;
}

.model-option {
  display: flex;
  flex-direction: column;
  width: 100%;
  padding: 6px 10px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  cursor: pointer;
  text-align: left;
  transition: background var(--duration);
}

.model-option:hover {
  background: var(--surface-hover);
}

.model-option.active {
  background: color-mix(in srgb, var(--primary) 12%, transparent);
}

.model-option span:first-child {
  font-size: 0.8125rem;
  color: var(--text);
  font-weight: 500;
}

.model-option.active span:first-child {
  color: var(--primary);
}

.model-option .model-desc {
  font-size: 0.6875rem;
  color: var(--text-tertiary);
  margin-top: 1px;
}

/* ─── Spin ─── */
@keyframes spin {
  to { transform: rotate(360deg); }
}

.spin {
  animation: spin 1s linear infinite;
}
</style>
