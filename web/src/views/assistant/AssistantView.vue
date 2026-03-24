<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { marked } from "marked";
import type { AssistantRetrievalTrace, RetrievalSettings, ConversationOut } from "../../api/modules/assistant";
import {
  streamAssistant,
  listConversations,
  getConversation,
  createConversation,
  deleteConversation,
  DEFAULT_RETRIEVAL_SETTINGS,
} from "../../api/modules/assistant";
import { listLlmChatModels } from "../../api/modules/llm-models";
import { listProjects, type LiteratureProject } from "../../api/modules/literature";
import {
  ChevronDown,
  ChevronRight,
  Database,
  FileText,
  Hash,
  Loader2,
  MessageSquarePlus,
  Send,
  Settings,
  Sparkles,
  User,
  Bot,
  CheckCircle2,
  Zap,
  Search,
  Filter,
  Layers,
  PenLine,
  Trash2,
  X,
  FolderOpen,
} from "lucide-vue-next";

marked.setOptions({ breaks: true, gfm: true });

type RetrievalStep = { step: string; message: string; done: boolean };

type MessagePhase = "retrieving" | "generating" | "done" | "error";

type ChatMessage = {
  id: string;
  query: string;
  answer: string;
  model: string;
  retrieval: AssistantRetrievalTrace | null;
  phase: MessagePhase;
  error: string;
  expandedChunks: Set<number>;
  expandedAbstracts: Set<number>;
  steps: RetrievalStep[];
  retrievalCollapsed: boolean;
};

type LocalConversation = {
  serverId: number;
  projectId: number;
  projectName: string;
  title: string;
  messageCount: number;
  messages: ChatMessage[];
  loaded: boolean;
};

const projects = ref<LiteratureProject[]>([]);
const selectedProjectId = ref<number | null>(null);
const conversations = ref<LocalConversation[]>([]);
const activeConvServerId = ref<number | null>(null);
const query = ref("");
const loading = ref(false);
const status = ref("");
const chatScrollRef = ref<HTMLElement | null>(null);
const showSettings = ref(false);
const modelSearch = ref("");
const showModelDropdown = ref(false);
const chatModelIds = ref<string[]>([]);

async function loadChatModels() {
  try {
    const rows = await listLlmChatModels();
    chatModelIds.value = rows.map((r) => r.model_id);
  } catch {
    chatModelIds.value = [];
  }
}

const filteredModels = computed(() => {
  const q = modelSearch.value.toLowerCase().trim();
  const list = chatModelIds.value;
  if (!q) return list;
  return list.filter((m) => m.toLowerCase().includes(q));
});

watch(showModelDropdown, (open) => {
  if (open) void loadChatModels();
});

function selectModel(model: string) {
  settings.value.llm_model = model;
  modelSearch.value = "";
  showModelDropdown.value = false;
  saveSettings();
}

const settings = ref<RetrievalSettings>({ ...DEFAULT_RETRIEVAL_SETTINGS });

function loadSettings() {
  try {
    const saved = localStorage.getItem("rag_settings");
    if (saved) Object.assign(settings.value, JSON.parse(saved));
  } catch { /* ignore */ }
}

function saveSettings() {
  localStorage.setItem("rag_settings", JSON.stringify(settings.value));
}

const activeConversation = computed(
  () => conversations.value.find((c) => c.serverId === activeConvServerId.value) || null
);

const activeProjectName = computed(() => {
  if (activeConversation.value) return activeConversation.value.projectName;
  const p = projects.value.find((item) => item.id === selectedProjectId.value);
  return p?.name || "未选择项目";
});

function renderMarkdown(md: string): string {
  if (!md) return "";
  return marked.parse(md) as string;
}

function scrollToBottom() {
  if (!chatScrollRef.value) return;
  chatScrollRef.value.scrollTop = chatScrollRef.value.scrollHeight;
}

async function loadConversations() {
  try {
    const list = await listConversations();
    const existing = new Map(conversations.value.map((c) => [c.serverId, c]));
    conversations.value = list.map((c) => {
      const ex = existing.get(c.id);
      if (ex) {
        ex.title = c.title;
        ex.messageCount = c.message_count;
        ex.projectName = c.project_name;
        return ex;
      }
      return {
        serverId: c.id,
        projectId: c.project_id,
        projectName: c.project_name,
        title: c.title,
        messageCount: c.message_count,
        messages: [],
        loaded: false,
      };
    });
  } catch { /* ignore */ }
}

async function selectConversation(serverId: number) {
  activeConvServerId.value = serverId;
  const conv = conversations.value.find((c) => c.serverId === serverId);
  if (!conv || conv.loaded) {
    await nextTick();
    scrollToBottom();
    return;
  }
  try {
    const detail = await getConversation(serverId);
    conv.messages = detail.messages.map((m) => {
      let retrieval: AssistantRetrievalTrace | null = null;
      try { retrieval = JSON.parse(m.retrieval_json); } catch { /* ignore */ }
      return {
        id: String(m.id),
        query: m.query,
        answer: m.answer,
        model: m.model,
        retrieval,
        phase: "done" as MessagePhase,
        error: "",
        expandedChunks: new Set<number>(),
        expandedAbstracts: new Set<number>(),
        steps: [],
      };
    });
    conv.loaded = true;
  } catch { /* ignore */ }
  await nextTick();
  scrollToBottom();
}

async function handleCreateConversation() {
  if (!selectedProjectId.value) {
    status.value = "请先选择一个文献项目";
    return;
  }
  const project = projects.value.find((p) => p.id === selectedProjectId.value);
  const pName = project?.name || "项目";
  try {
    const conv = await createConversation(selectedProjectId.value, `新对话 · ${pName}`);
    const local: LocalConversation = {
      serverId: conv.id,
      projectId: conv.project_id,
      projectName: conv.project_name,
      title: conv.title,
      messageCount: 0,
      messages: [],
      loaded: true,
    };
    conversations.value.unshift(local);
    activeConvServerId.value = conv.id;
    status.value = "";
  } catch (e) {
    status.value = String(e);
  }
}

async function handleDeleteConversation(serverId: number) {
  try {
    await deleteConversation(serverId);
    conversations.value = conversations.value.filter((c) => c.serverId !== serverId);
    if (activeConvServerId.value === serverId) {
      activeConvServerId.value = conversations.value[0]?.serverId || null;
    }
  } catch { /* ignore */ }
}

function truncateText(text: string, maxLen: number): string {
  if (!text) return "";
  return text.length > maxLen ? text.slice(0, maxLen) + "…" : text;
}

function toggleChunkExpand(message: ChatMessage, idx: number) {
  message.expandedChunks.has(idx) ? message.expandedChunks.delete(idx) : message.expandedChunks.add(idx);
}

function toggleAbstractExpand(message: ChatMessage, litId: number) {
  message.expandedAbstracts.has(litId) ? message.expandedAbstracts.delete(litId) : message.expandedAbstracts.add(litId);
}

async function sendMessage() {
  if (!query.value.trim()) { status.value = "请输入问题"; return; }
  if (!activeConversation.value) { status.value = "请先新建一个对话窗口"; return; }
  if (loading.value) return;
  loading.value = true;
  status.value = "";

  const conv = activeConversation.value;
  const rawQuery = query.value.trim();
  query.value = "";

  const message = reactive<ChatMessage>({
    id: crypto.randomUUID(),
    query: rawQuery,
    answer: "",
    model: "",
    retrieval: null,
    phase: "retrieving",
    error: "",
    expandedChunks: new Set(),
    expandedAbstracts: new Set(),
    steps: [],
    retrievalCollapsed: false,
  });
  conv.messages.push(message);
  await nextTick();
  scrollToBottom();

  try {
    await streamAssistant(
      conv.projectId,
      rawQuery,
      conv.serverId,
      settings.value,
      {
        onStep: (event) => {
          const last = message.steps[message.steps.length - 1];
          if (last && !last.done) last.done = true;
          message.steps.push({ step: event.step, message: event.message, done: false });
          if (event.step === "generating") {
            message.phase = "generating";
            message.retrievalCollapsed = true;
          }
          nextTick(scrollToBottom);
        },
        onMeta: (event) => {
          message.retrieval = event.retrieval;
          for (const s of message.steps) s.done = true;
          if (event.conversation_title) conv.title = event.conversation_title;
          nextTick(scrollToBottom);
        },
        onToken: (token) => {
          message.phase = "generating";
          message.answer += token;
          requestAnimationFrame(scrollToBottom);
        },
        onDone: (event) => {
          message.model = event.model;
          message.phase = "done";
          for (const s of message.steps) s.done = true;
          if (event.conversation_id) conv.serverId = event.conversation_id;
          if (event.conversation_title) conv.title = event.conversation_title;
          conv.messageCount = conv.messages.length;
        },
        onError: (errMsg) => {
          message.phase = "error";
          message.error = errMsg;
        }
      }
    );
    if (message.phase !== "done" && message.phase !== "error") message.phase = "done";
  } catch (error) {
    message.phase = "error";
    message.error = String(error);
  } finally {
    loading.value = false;
    await nextTick();
    scrollToBottom();
  }
}

function sendOnEnter(event: KeyboardEvent) {
  const ne = event as KeyboardEvent & { isComposing?: boolean };
  if (ne.isComposing || ne.keyCode === 229) return;
  if (event.key !== "Enter" || event.shiftKey) return;
  event.preventDefault();
  void sendMessage();
}

onMounted(async () => {
  loadSettings();
  void loadChatModels();
  projects.value = await listProjects();
  if (projects.value.length) selectedProjectId.value = projects.value[0].id;
  await loadConversations();
});
</script>

<template>
  <section class="page chat-page">
    <div class="chat-shell">
      <!-- Sidebar -->
      <aside class="chat-sidebar">
        <div class="chat-sidebar-head">
          <Sparkles :size="18" class="sidebar-head-icon" />
          <div>
            <h2 class="sidebar-title">科研助手</h2>
            <p class="sidebar-desc">RAG 增强对话</p>
          </div>
          <button class="icon-btn settings-btn" title="检索设置" @click="showSettings = !showSettings">
            <Settings :size="16" />
          </button>
        </div>

        <div class="field">
          <label for="assistant-project">文献项目</label>
          <select id="assistant-project" v-model.number="selectedProjectId" class="select">
            <option v-for="project in projects" :key="project.id" :value="project.id">
              {{ project.name }}（{{ project.document_count || 0 }}）
            </option>
          </select>
        </div>

        <button class="btn btn-primary new-chat-btn" @click="handleCreateConversation">
          <MessageSquarePlus :size="16" />
          新对话
        </button>

        <p v-if="status" class="status status-error" style="font-size: 0.75rem;">{{ status }}</p>

        <div class="conversation-list">
          <div
            v-for="conv in conversations"
            :key="conv.serverId"
            class="conversation-item"
            :class="{ active: activeConvServerId === conv.serverId }"
            @click="selectConversation(conv.serverId)"
          >
            <div class="conversation-item-top">
              <span class="conversation-title">{{ conv.title }}</span>
              <button class="conv-delete-btn" title="删除" @click.stop="handleDeleteConversation(conv.serverId)">
                <Trash2 :size="12" />
              </button>
            </div>
            <div class="conversation-item-bottom">
              <span class="project-tag">
                <FolderOpen :size="10" />
                {{ conv.projectName }}
              </span>
              <span class="conversation-meta">{{ conv.messageCount }} 条</span>
            </div>
          </div>
        </div>
      </aside>

      <!-- Settings Panel -->
      <Transition name="slide">
        <div v-if="showSettings" class="settings-panel">
          <div class="settings-header">
            <h3>检索参数设置</h3>
            <button class="icon-btn" @click="showSettings = false"><X :size="16" /></button>
          </div>
          <div class="settings-body">
            <div class="setting-group">
              <label>LLM 对话模型</label>
              <div class="model-selector">
                <div class="model-input-wrap" @click="showModelDropdown = true">
                  <input
                    v-model="modelSearch"
                    class="model-search-input"
                    :placeholder="settings.llm_model || '使用默认模型（点击搜索选择）'"
                    @focus="showModelDropdown = true"
                    @input="showModelDropdown = true"
                  />
                  <ChevronDown :size="14" class="model-chevron" />
                </div>
                <div v-if="settings.llm_model" class="model-current">
                  <span>{{ settings.llm_model }}</span>
                  <button class="model-clear" @click="settings.llm_model = ''; saveSettings()">
                    <X :size="12" />
                  </button>
                </div>
                <div v-if="showModelDropdown" class="model-dropdown" @mouseleave="showModelDropdown = false">
                  <p v-if="!filteredModels.length" class="model-dropdown-empty">
                    暂无可用对话模型。请确认 LLM_API_KEY 已配置，并等待服务同步（约数秒或定时任务）。
                  </p>
                  <div
                    v-for="m in filteredModels" :key="m"
                    class="model-option"
                    :class="{ selected: settings.llm_model === m }"
                    @click="selectModel(m)"
                  >
                    {{ m }}
                  </div>
                  <div v-if="!filteredModels.length" class="model-option empty">无匹配模型</div>
                </div>
              </div>
            </div>
            <div class="setting-group">
              <label>摘要 Rerank 阈值 <span class="setting-val">{{ settings.abstract_threshold.toFixed(2) }}</span></label>
              <input type="range" v-model.number="settings.abstract_threshold" min="0" max="1" step="0.05" @change="saveSettings" />
            </div>
            <div class="setting-group">
              <label>文档块 Rerank 阈值 <span class="setting-val">{{ settings.chunk_threshold.toFixed(2) }}</span></label>
              <input type="range" v-model.number="settings.chunk_threshold" min="0" max="1" step="0.05" @change="saveSettings" />
            </div>
            <div class="setting-group">
              <label>摘要向量 Top-K <span class="setting-val">{{ settings.abstract_top_k }}</span></label>
              <input type="range" v-model.number="settings.abstract_top_k" min="10" max="200" step="10" @change="saveSettings" />
            </div>
            <div class="setting-group">
              <label>文档块向量 Top-K <span class="setting-val">{{ settings.chunk_top_k }}</span></label>
              <input type="range" v-model.number="settings.chunk_top_k" min="10" max="200" step="10" @change="saveSettings" />
            </div>
            <div class="setting-group">
              <label>Rerank Top-N <span class="setting-val">{{ settings.rerank_top_n }}</span></label>
              <input type="range" v-model.number="settings.rerank_top_n" min="5" max="100" step="5" @change="saveSettings" />
            </div>
            <div class="setting-group">
              <label>最大上下文片段数 <span class="setting-val">{{ settings.max_context_chunks }}</span></label>
              <input type="range" v-model.number="settings.max_context_chunks" min="1" max="30" step="1" @change="saveSettings" />
            </div>
            <div class="setting-group">
              <label>最大入选文献数 <span class="setting-val">{{ settings.max_selected_literature }}</span></label>
              <input type="range" v-model.number="settings.max_selected_literature" min="1" max="20" step="1" @change="saveSettings" />
            </div>
            <button class="btn btn-ghost reset-btn" @click="settings = { ...DEFAULT_RETRIEVAL_SETTINGS }; saveSettings()">
              恢复默认
            </button>
          </div>
        </div>
      </Transition>

      <!-- Main Chat -->
      <main class="chat-main">
        <header class="chat-header">
          <div class="chat-header-info">
            <h2 class="chat-header-title">{{ activeConversation?.title || "请选择或新建对话" }}</h2>
            <p class="status">{{ activeProjectName }} · 双阶段检索 + Rerank</p>
          </div>
          <span class="badge badge-primary">RAG</span>
        </header>

        <section ref="chatScrollRef" class="chat-scroll">
          <template v-if="activeConversation?.messages.length">
            <article v-for="message in activeConversation.messages" :key="message.id" class="turn">
              <!-- User Bubble -->
              <div class="bubble user-bubble">
                <div class="bubble-avatar user-avatar-bubble"><User :size="14" /></div>
                <div class="bubble-body"><p class="bubble-text">{{ message.query }}</p></div>
              </div>

              <!-- Assistant Response Area -->
              <div class="assistant-area">
                <div class="bubble-avatar assistant-avatar-bubble"><Bot :size="14" /></div>
                <div class="assistant-content">
                  <!-- Retrieval section (collapsible) -->
                  <div v-if="message.steps.length" class="retrieval-section">
                    <!-- Collapsed summary bar -->
                    <button
                      v-if="message.retrievalCollapsed"
                      class="retrieval-summary-bar"
                      @click="message.retrievalCollapsed = false"
                    >
                      <CheckCircle2 :size="14" class="summary-check" />
                      <span class="summary-text">
                        检索完成 · {{ message.steps.length }} 步骤
                        <template v-if="message.retrieval">
                          · {{ message.retrieval.abstract_candidates.length }} 篇文献
                          · {{ message.retrieval.used_context_chunks.length }} 片段
                        </template>
                      </span>
                      <ChevronRight :size="14" class="summary-arrow" />
                    </button>

                    <!-- Expanded view -->
                    <template v-else>
                      <div
                        v-if="message.phase === 'generating' || message.phase === 'done'"
                        class="retrieval-collapse-bar"
                      >
                        <button class="collapse-toggle" @click="message.retrievalCollapsed = true">
                          <ChevronDown :size="13" />
                          <span>收起检索详情</span>
                        </button>
                      </div>

                      <!-- Real-time retrieval steps -->
                      <div class="retrieval-steps">
                        <div
                          v-for="(s, si) in message.steps" :key="si"
                          class="retrieval-step" :class="{ active: !s.done, completed: s.done }"
                        >
                          <div class="step-icon" :class="{ spinning: !s.done }">
                            <Zap v-if="s.step === 'embedding'" :size="14" />
                            <Search v-else-if="s.step === 'abstract_search'" :size="14" />
                            <Filter v-else-if="s.step === 'abstract_rerank' || s.step === 'chunk_rerank'" :size="14" />
                            <Layers v-else-if="s.step === 'chunk_search'" :size="14" />
                            <PenLine v-else-if="s.step === 'generating'" :size="14" />
                            <Search v-else :size="14" />
                          </div>
                          <span class="step-label">{{ s.message }}</span>
                          <CheckCircle2 v-if="s.done" :size="14" class="step-done-icon" />
                          <Loader2 v-else :size="14" class="step-loading-icon spin" />
                        </div>
                      </div>

                      <!-- Retrieval results panel -->
                      <div v-if="message.retrieval && (message.phase === 'generating' || message.phase === 'done')" class="retrieval-panel">
                        <div class="retrieved-docs">
                          <div class="retrieved-docs-header">
                            <Database :size="13" />
                            <span>检索到的文献 ({{ message.retrieval.abstract_candidates.length }})</span>
                          </div>
                          <div class="doc-chips">
                            <button
                              v-for="lit in message.retrieval.abstract_candidates"
                              :key="`${message.id}-lit-${lit.literature_id}`"
                              class="doc-chip"
                              :class="{ expanded: message.expandedAbstracts.has(lit.literature_id) }"
                              @click="toggleAbstractExpand(message, lit.literature_id)"
                            >
                              <div class="doc-chip-header">
                                <Hash :size="11" />
                                <span class="doc-chip-id">{{ lit.literature_id }}</span>
                                <span class="doc-chip-title">{{ truncateText(lit.title, 40) }}</span>
                                <span class="doc-chip-score">{{ lit.score.toFixed(3) }}</span>
                                <ChevronRight :size="12" class="doc-chip-arrow" />
                              </div>
                              <div v-if="message.expandedAbstracts.has(lit.literature_id)" class="doc-chip-preview">
                                {{ truncateText(lit.abstract_preview, 200) }}
                              </div>
                            </button>
                          </div>
                        </div>
                        <div class="retrieved-docs">
                          <div class="retrieved-docs-header">
                            <FileText :size="13" />
                            <span>引用的文档片段 ({{ message.retrieval.used_context_chunks.length }})</span>
                          </div>
                          <div class="chunk-list">
                            <button
                              v-for="(chunk, idx) in message.retrieval.used_context_chunks"
                              :key="`${message.id}-chunk-${idx}`"
                              class="chunk-item"
                              :class="{ expanded: message.expandedChunks.has(idx) }"
                              @click="toggleChunkExpand(message, idx)"
                            >
                              <div class="chunk-header">
                                <span class="chunk-badge">文献 #{{ chunk.literature_id }}</span>
                                <span class="chunk-score">score {{ chunk.score.toFixed(3) }}</span>
                                <ChevronDown :size="12" class="chunk-arrow" />
                              </div>
                              <div v-if="message.expandedChunks.has(idx)" class="chunk-preview">{{ truncateText(chunk.text, 300) }}</div>
                              <div v-else class="chunk-snippet">{{ truncateText(chunk.text, 80) }}</div>
                            </button>
                          </div>
                        </div>
                      </div>
                    </template>
                  </div>

                  <!-- Answer -->
                  <div v-if="message.answer" class="answer-bubble">
                    <div class="chat-answer markdown-body" v-html="renderMarkdown(message.answer)"></div>
                    <span v-if="message.phase === 'generating'" class="cursor-blink">▌</span>
                  </div>
                  <div v-if="message.phase === 'error'" class="answer-bubble error-bubble">
                    <p class="status status-error">{{ message.error }}</p>
                  </div>
                  <div v-if="message.phase === 'done' && message.model" class="answer-meta">
                    <Sparkles :size="11" /><span>{{ message.model }}</span>
                  </div>
                </div>
              </div>
            </article>
          </template>

          <div v-else class="empty-chat">
            <div class="empty-chat-icon"><Sparkles :size="32" /></div>
            <h3>今天有什么可以帮到你？</h3>
            <p>选择项目并新建对话后，助手会实时展示每一步检索进度，并流式输出回答。</p>
          </div>
        </section>

        <footer class="chat-composer">
          <div class="composer-inner">
            <textarea
              v-model="query"
              class="composer-input"
              rows="2"
              placeholder="给 ResearchHub 助手发送消息..."
              :disabled="!activeConversation || loading"
              @keydown="sendOnEnter"
            />
            <button
              class="btn btn-primary send-btn"
              :disabled="!activeConversation || loading || !query.trim()"
              @click="sendMessage"
            >
              <Send :size="16" />
            </button>
          </div>
          <span class="composer-hint">Enter 发送 · Shift+Enter 换行</span>
        </footer>
      </main>
    </div>
  </section>
</template>

<style scoped>
.chat-page { padding: 0; height: calc(100vh - var(--header-h)); }
.chat-shell { display: grid; grid-template-columns: 280px minmax(0, 1fr); height: 100%; position: relative; }

/* ─── Chat Sidebar ─── */
.chat-sidebar {
  border-right: 1px solid var(--surface-border);
  background: var(--surface);
  padding: 20px 16px;
  display: flex; flex-direction: column; gap: 12px;
  overflow: hidden;
}
.chat-sidebar-head { display: flex; align-items: center; gap: 10px; }
.sidebar-head-icon { color: var(--primary); }
.sidebar-title { margin: 0; font-size: 0.9375rem; font-weight: 700; }
.sidebar-desc { margin: 2px 0 0; font-size: 0.6875rem; color: var(--text-tertiary); }

.icon-btn {
  background: none; border: 1px solid var(--surface-border); border-radius: var(--radius-sm);
  width: 30px; height: 30px; display: flex; align-items: center; justify-content: center;
  cursor: pointer; color: var(--text-secondary); transition: all var(--duration);
}
.icon-btn:hover { background: var(--surface-hover); color: var(--text); border-color: #CBD5E1; }

.settings-btn { margin-left: auto; }

.new-chat-btn { width: 100%; }
.conversation-list { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; margin-top: 4px; }

.conversation-item {
  display: flex; flex-direction: column; gap: 4px;
  padding: 10px 12px; border: 1px solid transparent; border-radius: var(--radius-md);
  background: none; cursor: pointer; text-align: left; font-family: inherit;
  transition: background var(--duration), border-color var(--duration);
}
.conversation-item:hover { background: var(--surface-hover); }
.conversation-item.active { background: var(--primary-surface); border-color: rgba(30, 64, 175, 0.15); }

.conversation-item-top { display: flex; align-items: center; gap: 6px; }
.conversation-title {
  flex: 1; font-size: 0.8125rem; font-weight: 600; color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.conv-delete-btn {
  background: none; border: none; cursor: pointer; color: var(--text-tertiary);
  padding: 2px; border-radius: 4px; display: flex; align-items: center; justify-content: center;
  opacity: 0; transition: opacity var(--duration), color var(--duration);
}
.conversation-item:hover .conv-delete-btn { opacity: 1; }
.conv-delete-btn:hover { color: var(--danger); }

.conversation-item-bottom { display: flex; align-items: center; gap: 6px; }
.project-tag {
  display: inline-flex; align-items: center; gap: 3px;
  font-size: 0.625rem; font-weight: 600;
  color: var(--primary); background: var(--primary-light);
  padding: 1px 6px; border-radius: 4px;
}
.conversation-meta { font-size: 0.6875rem; color: var(--text-tertiary); }

/* ─── Settings Panel ─── */
.settings-panel {
  position: absolute; top: 0; left: 280px; z-index: 20;
  width: 320px; height: 100%;
  background: var(--surface); border-right: 1px solid var(--surface-border);
  box-shadow: var(--shadow-lg);
  display: flex; flex-direction: column;
}
.settings-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 18px; border-bottom: 1px solid var(--surface-border);
}
.settings-header h3 { margin: 0; font-size: 0.9375rem; font-weight: 700; }
.settings-body { flex: 1; overflow-y: auto; padding: 18px; display: flex; flex-direction: column; gap: 18px; }

.setting-group { display: flex; flex-direction: column; gap: 6px; }
.setting-group label {
  font-size: 0.8125rem; font-weight: 600; color: var(--text-secondary);
  display: flex; align-items: center; justify-content: space-between;
}
.setting-val {
  font-size: 0.75rem; font-weight: 700; color: var(--primary);
  background: var(--primary-light); padding: 1px 8px; border-radius: 4px;
}
.setting-group input[type="range"] {
  width: 100%; accent-color: var(--primary); height: 6px; cursor: pointer;
}
.reset-btn { margin-top: 8px; font-size: 0.8125rem; }

.slide-enter-active, .slide-leave-active { transition: transform 250ms ease, opacity 250ms ease; }
.slide-enter-from, .slide-leave-to { transform: translateX(-12px); opacity: 0; }

/* ─── Model Selector ─── */
.model-selector { position: relative; }
.model-input-wrap {
  display: flex; align-items: center; gap: 6px;
  border: 1px solid var(--surface-border); border-radius: var(--radius-sm);
  padding: 7px 10px; cursor: pointer; background: var(--bg);
  transition: border-color var(--duration);
}
.model-input-wrap:focus-within { border-color: var(--primary); }
.model-search-input {
  flex: 1; border: none; outline: none; background: none; font-size: 0.8125rem;
  font-family: inherit; color: var(--text); min-width: 0;
}
.model-search-input::placeholder { color: var(--text-tertiary); font-size: 0.75rem; }
.model-chevron { color: var(--text-tertiary); flex-shrink: 0; }
.model-current {
  display: flex; align-items: center; gap: 6px; margin-top: 6px;
  font-size: 0.75rem; font-weight: 600; color: var(--primary);
  background: var(--primary-light); padding: 4px 8px; border-radius: 4px;
}
.model-current span { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.model-clear {
  background: none; border: none; cursor: pointer; color: var(--text-tertiary);
  padding: 2px; display: flex; align-items: center; border-radius: 3px;
}
.model-clear:hover { color: var(--danger); }
.model-dropdown {
  position: absolute; top: 100%; left: 0; right: 0; z-index: 30;
  background: var(--surface); border: 1px solid var(--surface-border);
  border-radius: var(--radius-sm); box-shadow: var(--shadow-lg);
  max-height: 240px; overflow-y: auto; margin-top: 4px;
}
.model-dropdown-empty {
  margin: 0; padding: 10px 12px; font-size: 0.75rem; color: var(--text-tertiary); line-height: 1.4;
}
.model-option {
  padding: 8px 12px; font-size: 0.8125rem; color: var(--text);
  cursor: pointer; transition: background var(--duration);
}
.model-option:hover { background: var(--surface-hover); }
.model-option.selected { background: var(--primary-surface); color: var(--primary); font-weight: 600; }
.model-option.empty { color: var(--text-tertiary); font-style: italic; cursor: default; }

/* ─── Chat Main ─── */
.chat-main { display: grid; grid-template-rows: auto 1fr auto; min-height: 0; background: var(--bg); }

.chat-header {
  display: flex; justify-content: space-between; align-items: center; gap: 12px;
  padding: 14px 24px; border-bottom: 1px solid var(--surface-border); background: var(--surface);
}
.chat-header-title { margin: 0; font-size: 0.9375rem; font-weight: 700; }

.chat-scroll { overflow-y: auto; padding: 24px; display: flex; flex-direction: column; gap: 24px; min-height: 0; }
.turn { display: flex; flex-direction: column; gap: 16px; }

/* ─── User Bubble ─── */
.bubble { display: flex; gap: 10px; max-width: 80%; }
.user-bubble { align-self: flex-end; flex-direction: row-reverse; }
.bubble-avatar {
  flex-shrink: 0; width: 30px; height: 30px; display: flex;
  align-items: center; justify-content: center; border-radius: 8px;
}
.user-avatar-bubble { background: var(--primary-light); color: var(--primary); }
.assistant-avatar-bubble { background: var(--accent-light); color: var(--accent); position: sticky; top: 0; }
.bubble-body { border-radius: var(--radius-lg); padding: 12px 16px; font-size: 0.875rem; }
.user-bubble .bubble-body { background: var(--primary); color: white; border-bottom-right-radius: 4px; }
.bubble-text { margin: 0; white-space: pre-wrap; line-height: 1.6; }

/* ─── Assistant Area ─── */
.assistant-area { display: flex; gap: 10px; align-items: flex-start; max-width: 88%; }
.assistant-content { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 10px; }

/* ─── Retrieval Section (Collapsible) ─── */
.retrieval-section { display: flex; flex-direction: column; gap: 6px; }

.retrieval-summary-bar {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 14px; border-radius: var(--radius-md);
  background: #F0FDF4; border: 1px solid #BBF7D0;
  cursor: pointer; font-family: inherit; text-align: left;
  transition: all var(--duration);
}
.retrieval-summary-bar:hover { background: #DCFCE7; border-color: #86EFAC; }
.summary-check { color: #16A34A; flex-shrink: 0; }
.summary-text { flex: 1; font-size: 0.8125rem; font-weight: 500; color: #15803D; }
.summary-arrow { color: #86EFAC; flex-shrink: 0; transition: transform var(--duration); }
.retrieval-summary-bar:hover .summary-arrow { transform: translateX(2px); }

.retrieval-collapse-bar { display: flex; justify-content: flex-end; }
.collapse-toggle {
  display: flex; align-items: center; gap: 4px;
  background: none; border: none; cursor: pointer;
  font-size: 0.6875rem; font-weight: 500; color: var(--text-tertiary);
  font-family: inherit; padding: 4px 8px; border-radius: var(--radius-sm);
  transition: all var(--duration);
}
.collapse-toggle:hover { color: var(--primary); background: var(--primary-light); }

/* ─── Retrieval Steps ─── */
.retrieval-steps { display: flex; flex-direction: column; gap: 4px; }
.retrieval-step {
  display: flex; align-items: center; gap: 10px;
  padding: 10px 14px; border-radius: var(--radius-md);
  background: var(--surface); border: 1px solid var(--surface-border);
  animation: fadeSlideIn 250ms ease; transition: opacity 0.3s, border-color 0.3s;
}
.retrieval-step.active { border-color: rgba(30, 64, 175, 0.25); background: var(--primary-surface); }
.retrieval-step.completed { opacity: 0.7; }
.step-icon {
  flex-shrink: 0; width: 26px; height: 26px; display: flex;
  align-items: center; justify-content: center; border-radius: 7px;
  background: var(--primary-light); color: var(--primary);
}
.step-icon.spinning { animation: spinPulse 1.5s ease-in-out infinite; }
@keyframes spinPulse { 0% { transform: rotate(0deg); } 50% { transform: rotate(180deg); } 100% { transform: rotate(360deg); } }
.step-label { font-size: 0.8125rem; font-weight: 500; color: var(--text); flex: 1; }
.step-done-icon { color: var(--accent); flex-shrink: 0; }
.step-loading-icon { color: var(--primary); flex-shrink: 0; }
.spin { animation: spinAnim 1s linear infinite; }
@keyframes spinAnim { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
@keyframes fadeSlideIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

/* ─── Retrieval Panel ─── */
.retrieval-panel { display: flex; flex-direction: column; gap: 10px; animation: fadeSlideIn 300ms ease; }
.retrieved-docs { display: flex; flex-direction: column; gap: 6px; }
.retrieved-docs-header {
  display: flex; align-items: center; gap: 5px;
  font-size: 0.6875rem; font-weight: 600; color: var(--text-tertiary);
  text-transform: uppercase; letter-spacing: 0.04em; padding: 0 2px;
}

.doc-chips { display: flex; flex-direction: column; gap: 4px; }
.doc-chip {
  display: flex; flex-direction: column; padding: 0;
  border: 1px solid var(--surface-border); border-radius: var(--radius-sm);
  background: var(--surface); cursor: pointer; text-align: left; font-family: inherit;
  transition: border-color var(--duration), box-shadow var(--duration);
}
.doc-chip:hover { border-color: #CBD5E1; }
.doc-chip.expanded { border-color: rgba(30, 64, 175, 0.2); }
.doc-chip-header { display: flex; align-items: center; gap: 6px; padding: 8px 10px; font-size: 0.75rem; color: var(--text-secondary); }
.doc-chip-id { font-weight: 700; color: var(--primary); font-size: 0.6875rem; }
.doc-chip-title { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; color: var(--text); }
.doc-chip-score { font-size: 0.625rem; font-weight: 600; color: var(--accent); background: var(--accent-light); padding: 1px 6px; border-radius: 4px; flex-shrink: 0; }
.doc-chip-arrow { flex-shrink: 0; color: var(--text-tertiary); transition: transform var(--duration); }
.doc-chip.expanded .doc-chip-arrow { transform: rotate(90deg); }
.doc-chip-preview {
  padding: 0 10px 10px; font-size: 0.75rem; line-height: 1.65; color: var(--text-secondary);
  border-top: 1px solid var(--surface-border); padding-top: 8px; margin: 0 10px; margin-bottom: 10px;
}

.chunk-list { display: flex; flex-direction: column; gap: 4px; }
.chunk-item {
  display: flex; flex-direction: column; padding: 0;
  border: 1px solid var(--surface-border); border-radius: var(--radius-sm);
  background: var(--surface); cursor: pointer; text-align: left; font-family: inherit;
  transition: border-color var(--duration);
}
.chunk-item:hover { border-color: #CBD5E1; }
.chunk-item.expanded { border-color: rgba(30, 64, 175, 0.2); }
.chunk-header { display: flex; align-items: center; gap: 8px; padding: 8px 10px; font-size: 0.75rem; }
.chunk-badge { font-size: 0.625rem; font-weight: 700; color: var(--primary); background: var(--primary-light); padding: 2px 6px; border-radius: 4px; }
.chunk-score { font-size: 0.625rem; color: var(--text-tertiary); }
.chunk-arrow { margin-left: auto; flex-shrink: 0; color: var(--text-tertiary); transition: transform var(--duration); }
.chunk-item.expanded .chunk-arrow { transform: rotate(180deg); }
.chunk-snippet { padding: 0 10px 8px; font-size: 0.6875rem; color: var(--text-tertiary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.chunk-preview {
  padding: 0 10px 10px; font-size: 0.75rem; line-height: 1.65; color: var(--text-secondary);
  border-top: 1px solid var(--surface-border); padding-top: 8px; margin: 0 10px; margin-bottom: 10px;
  white-space: pre-wrap; word-break: break-word;
}

/* ─── Answer Bubble — macOS-style ─── */
.answer-bubble {
  border-radius: 12px; padding: 20px 24px;
  background: #FFFFFF;
  border: 1px solid rgba(0, 0, 0, 0.06);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(0, 0, 0, 0.03);
  animation: fadeSlideIn 200ms ease; position: relative;
}
.error-bubble { border-color: rgba(239, 68, 68, 0.2); background: #FEF2F2; box-shadow: none; }
.chat-answer {
  line-height: 1.8; font-size: 0.9rem; color: #1D1D1F;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Headings */
.markdown-body :deep(h1),
.markdown-body :deep(h2),
.markdown-body :deep(h3),
.markdown-body :deep(h4) {
  margin: 1.2em 0 0.5em; font-weight: 600; color: #1D1D1F; line-height: 1.35;
  letter-spacing: -0.01em;
}
.markdown-body :deep(h1) { font-size: 1.375rem; font-weight: 700; }
.markdown-body :deep(h2) { font-size: 1.175rem; font-weight: 700; padding-bottom: 0.3em; border-bottom: 1px solid rgba(0, 0, 0, 0.06); }
.markdown-body :deep(h3) { font-size: 1.05rem; }

/* Paragraphs */
.markdown-body :deep(p) { margin: 0.6em 0; line-height: 1.8; color: #424245; }

/* Lists */
.markdown-body :deep(ul),
.markdown-body :deep(ol) { margin: 0.6em 0; padding-left: 1.6em; }
.markdown-body :deep(li) { margin: 0.35em 0; line-height: 1.75; color: #424245; }
.markdown-body :deep(li)::marker { color: #86868B; }

/* Bold & Emphasis */
.markdown-body :deep(strong) { font-weight: 600; color: #1D1D1F; }
.markdown-body :deep(em) { font-style: italic; color: #515154; }

/* Inline code */
.markdown-body :deep(code) {
  background: #F5F5F7; padding: 2px 7px; border-radius: 5px;
  font-size: 0.84em; font-family: "SF Mono", "JetBrains Mono", "Fira Code", Menlo, monospace;
  color: #D12F6D; border: 1px solid rgba(0, 0, 0, 0.04);
}

/* Code blocks */
.markdown-body :deep(pre) {
  background: #1D1D1F; color: #F5F5F7;
  padding: 16px 20px; border-radius: 10px;
  overflow-x: auto; margin: 1em 0;
  font-size: 0.8125rem; line-height: 1.65;
  border: 1px solid rgba(0, 0, 0, 0.08);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
.markdown-body :deep(pre code) {
  background: none; padding: 0; color: inherit;
  font-size: inherit; border: none;
}

/* Blockquote */
.markdown-body :deep(blockquote) {
  border-left: 3px solid #0071E3; padding: 10px 16px; margin: 1em 0;
  background: #F5F5F7; border-radius: 0 8px 8px 0;
  color: #515154;
}
.markdown-body :deep(blockquote p) { margin: 0.3em 0; }

/* Horizontal rule */
.markdown-body :deep(hr) { border: none; border-top: 1px solid rgba(0, 0, 0, 0.08); margin: 1.5em 0; }

/* Table — macOS clean style */
.markdown-body :deep(table) {
  width: 100%; border-collapse: separate; border-spacing: 0;
  margin: 1em 0; font-size: 0.84rem;
  border: 1px solid rgba(0, 0, 0, 0.08); border-radius: 8px;
  overflow: hidden;
}
.markdown-body :deep(th) {
  background: #F5F5F7; font-weight: 600; color: #1D1D1F;
  padding: 10px 14px; text-align: left;
  border-bottom: 1px solid rgba(0, 0, 0, 0.08);
}
.markdown-body :deep(td) {
  padding: 10px 14px; text-align: left; color: #424245;
  border-bottom: 1px solid rgba(0, 0, 0, 0.04);
}
.markdown-body :deep(tr:last-child td) { border-bottom: none; }
.markdown-body :deep(tr:hover td) { background: #FBFBFD; }

/* Links */
.markdown-body :deep(a) { color: #0071E3; text-decoration: none; }
.markdown-body :deep(a:hover) { text-decoration: underline; }

/* Images */
.markdown-body :deep(img) { max-width: 100%; border-radius: 8px; margin: 0.8em 0; }

/* First/last child margin reset */
.markdown-body :deep(> *:first-child) { margin-top: 0; }
.markdown-body :deep(> *:last-child) { margin-bottom: 0; }

.cursor-blink { color: #0071E3; animation: blink 0.8s step-end infinite; font-weight: 300; font-size: 1rem; }
@keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }
.answer-meta { display: flex; align-items: center; gap: 4px; font-size: 0.625rem; color: var(--text-tertiary); padding: 0 2px; }

/* ─── Empty Chat ─── */
.empty-chat { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; color: var(--text-tertiary); gap: 12px; }
.empty-chat-icon { width: 64px; height: 64px; display: flex; align-items: center; justify-content: center; border-radius: 16px; background: var(--primary-light); color: var(--primary); }
.empty-chat h3 { margin: 0; font-size: 1.125rem; color: var(--text-secondary); }
.empty-chat p { margin: 0; font-size: 0.875rem; max-width: 40ch; }

/* ─── Composer ─── */
.chat-composer { padding: 16px 24px 20px; background: var(--surface); border-top: 1px solid var(--surface-border); display: flex; flex-direction: column; gap: 6px; }
.composer-inner { display: flex; gap: 8px; align-items: flex-end; }
.composer-input {
  flex: 1; border: 1px solid var(--surface-border); border-radius: var(--radius-md);
  padding: 10px 14px; resize: none; min-height: 44px; max-height: 160px;
  font-size: 0.875rem; font-family: inherit; color: var(--text); background: var(--bg);
  outline: none; transition: border-color var(--duration), box-shadow var(--duration);
}
.composer-input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px rgba(30, 64, 175, 0.1); }
.send-btn { flex-shrink: 0; width: 40px; height: 40px; padding: 0; border-radius: 10px; }
.composer-hint { font-size: 0.6875rem; color: var(--text-tertiary); padding-left: 2px; }

/* ─── Responsive ─── */
@media (max-width: 1024px) {
  .chat-shell { grid-template-columns: 1fr; }
  .chat-sidebar { display: none; }
  .settings-panel { left: 0; }
}
@media (max-width: 768px) {
  .bubble { max-width: 95%; }
  .assistant-area { max-width: 100%; }
  .chat-scroll { padding: 16px; }
}
</style>
