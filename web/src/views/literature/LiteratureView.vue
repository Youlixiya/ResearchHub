<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import axios from "axios";
import {
  getImportProgress,
  importArxiv,
  importLiteratureFromPdf,
  uploadLiteraturePdf,
} from "../../api/modules/literature";
import { useLiteratureStore } from "../../stores/literature";
import LiteratureThumbnail from "../../components/LiteratureThumbnail.vue";
import PdfScrollViewer from "../../components/PdfScrollViewer.vue";
import {
  ArrowLeft,
  BookOpen,
  Download,
  Eye,
  FileText,
  FolderOpen,
  Plus,
  RotateCcw,
  Trash2,
  Upload,
  X,
} from "lucide-vue-next";

const store = useLiteratureStore();
const arxivInput = ref("");
const status = ref("");
const newProjectName = ref("");
const newProjectDescription = ref("");
const showCreateForm = ref(false);
const selectedItem = ref<ReturnType<typeof findItemById> | null>(null);
const showDetail = ref(false);
const showPdfViewer = ref(false);
const pdfViewerUrl = ref("");
const pdfViewerTitle = ref("");
const importRunning = ref(false);
const importProgressPercent = ref(0);
const importProgressMessage = ref("");
const importProgressStep = ref("");

const pdfFileInput = ref<HTMLInputElement | null>(null);
const newImportPdfInput = ref<HTMLInputElement | null>(null);
const pdfUploadLiteratureId = ref<number | null>(null);
const importFromPdfBusy = ref(false);

let progressTimer: number | null = null;

const currentProject = computed(() => store.projects.find((p) => p.id === store.selectedProjectId) ?? null);

function errorText(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return String(error.response?.data?.detail ?? error.message);
  }
  return String(error);
}

async function oneClickImportArxiv() {
  if (store.selectedProjectId === null) {
    status.value = "请先创建并选择一个项目";
    return;
  }
  if (!arxivInput.value.trim()) {
    status.value = "请先输入 arXiv ID 或 URL";
    return;
  }
  const progressId = typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `import-${Date.now()}`;
  importRunning.value = true;
  importProgressPercent.value = 0;
  importProgressStep.value = "init";
  importProgressMessage.value = "正在初始化导入任务...";
  if (progressTimer) {
    window.clearInterval(progressTimer);
    progressTimer = null;
  }
  progressTimer = window.setInterval(async () => {
    try {
      const progress = await getImportProgress(progressId);
      importProgressPercent.value = progress.percent;
      importProgressStep.value = progress.step;
      importProgressMessage.value = progress.error || progress.message;
      if (progress.done && progressTimer) {
        window.clearInterval(progressTimer);
        progressTimer = null;
      }
    } catch {
      // progress endpoint may not be ready at very beginning
    }
  }, 1200);
  try {
    const imported = await importArxiv(arxivInput.value, store.selectedProjectId, progressId);
    status.value = `导入成功：${imported.title}`;
    importProgressPercent.value = 100;
    importProgressStep.value = "done";
    importProgressMessage.value = "导入完成：PDF解析、分块和向量化已结束";
    await store.fetchItems();
    await store.fetchProjects();
  } catch (error) {
    status.value = `导入失败: ${errorText(error)}`;
    importProgressStep.value = "failed";
    importProgressMessage.value = status.value;
  } finally {
    importRunning.value = false;
    if (progressTimer) {
      window.clearInterval(progressTimer);
      progressTimer = null;
    }
  }
}

async function createProject() {
  if (!newProjectName.value.trim()) {
    status.value = "请输入项目名称";
    return;
  }
  try {
    await store.createProjectAndSelect(newProjectName.value.trim(), newProjectDescription.value.trim());
    newProjectName.value = "";
    newProjectDescription.value = "";
    showCreateForm.value = false;
    status.value = "项目创建成功，已进入项目管理";
    await store.fetchItems();
  } catch (error) {
    status.value = `项目创建失败: ${errorText(error)}`;
  }
}

async function openProject(projectId: number) {
  store.selectedProjectId = projectId;
  status.value = "";
  try {
    await store.fetchItems();
  } catch (error) {
    status.value = `加载文献失败: ${errorText(error)}`;
  }
}

function backToProjects() {
  store.selectedProjectId = null;
  store.items = [];
  arxivInput.value = "";
  status.value = "";
  closeLiteratureDetail();
  closePdfViewer();
}

function toggleCreateForm() {
  showCreateForm.value = !showCreateForm.value;
  status.value = "";
}

function findItemById(itemId: number) {
  return store.items.find((item) => item.id === itemId) ?? null;
}

function openLiteratureDetail(itemId: number) {
  selectedItem.value = findItemById(itemId);
  showDetail.value = true;
}

function closeLiteratureDetail() {
  showDetail.value = false;
  selectedItem.value = null;
}

function openPdfViewer(literatureId: number, title: string) {
  if (!literatureId) {
    status.value = "无法打开 PDF：文献标识不存在";
    return;
  }
  pdfViewerUrl.value = `/api/v1/literature/${literatureId}/pdf`;
  pdfViewerTitle.value = title;
  showPdfViewer.value = true;
}

function closePdfViewer() {
  showPdfViewer.value = false;
  pdfViewerUrl.value = "";
  pdfViewerTitle.value = "";
}

function pdfAuthToken(): string {
  return localStorage.getItem("access_token") || "";
}

function abstractPreview(text: string) {
  const normalized = text?.trim() ?? "";
  if (!normalized) return "暂无摘要";
  return normalized.length > 120 ? `${normalized.slice(0, 120)}...` : normalized;
}

async function removeProject(projectId: number) {
  const target = store.projects.find((project) => project.id === projectId);
  if (!target) return;
  const confirmed = window.confirm(`确认删除项目「${target.name}」吗？该项目下文献会一并删除。`);
  if (!confirmed) return;
  try {
    await store.deleteProjectById(projectId);
    if (store.selectedProjectId === null) {
      status.value = `已删除项目：${target.name}`;
    }
  } catch (error) {
    status.value = `删除项目失败: ${errorText(error)}`;
  }
}

function triggerPdfUpload(literatureId: number) {
  pdfUploadLiteratureId.value = literatureId;
  pdfFileInput.value?.click();
}

async function onPdfFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  const litId = pdfUploadLiteratureId.value;
  pdfUploadLiteratureId.value = null;
  input.value = "";
  if (!file || litId == null) return;
  if (!file.name.toLowerCase().endsWith(".pdf") && file.type !== "application/pdf") {
    status.value = "请选择 PDF 文件";
    return;
  }
  try {
    status.value = "正在上传 PDF…";
    await uploadLiteraturePdf(litId, file);
    await store.fetchItems();
    await store.fetchProjects();
    const item = findItemById(litId);
    status.value = item ? `已更新 PDF：${item.title}` : "PDF 上传成功";
    if (selectedItem.value?.id === litId) {
      selectedItem.value = findItemById(litId);
    }
  } catch (error) {
    status.value = `PDF 上传失败: ${errorText(error)}`;
  }
}

function triggerImportFromPdf() {
  if (store.selectedProjectId === null) {
    status.value = "请先选择项目";
    return;
  }
  newImportPdfInput.value?.click();
}

async function onNewImportPdfFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  const projectId = store.selectedProjectId;
  if (!file || projectId === null) return;
  if (!file.name.toLowerCase().endsWith(".pdf") && file.type !== "application/pdf") {
    status.value = "请选择 PDF 文件";
    return;
  }
  importFromPdfBusy.value = true;
  try {
    status.value = "正在从 PDF 推断元数据并上传…";
    const item = await importLiteratureFromPdf(projectId, file);
    await store.fetchItems();
    await store.fetchProjects();
    status.value = `已添加文献：${item.title}`;
  } catch (error) {
    status.value = `PDF 导入失败: ${errorText(error)}`;
  } finally {
    importFromPdfBusy.value = false;
  }
}

async function removeLiterature(itemId: number) {
  const target = findItemById(itemId);
  if (!target) return;
  const confirmed = window.confirm(`确认删除文献「${target.title}」吗？该操作不可撤销。`);
  if (!confirmed) return;
  try {
    await store.deleteLiteratureById(itemId);
    if (selectedItem.value?.id === itemId) closeLiteratureDetail();
    if (showPdfViewer.value && pdfViewerUrl.value.endsWith(`/literature/${itemId}/pdf`)) closePdfViewer();
    status.value = `已删除文献：${target.title}`;
  } catch (error) {
    status.value = `删除文献失败: ${errorText(error)}`;
  }
}

onMounted(async () => {
  await store.fetchProjects();
});

onBeforeUnmount(() => {
  clearPdfViewerState();
  if (progressTimer) {
    window.clearInterval(progressTimer);
    progressTimer = null;
  }
});
</script>

<template>
  <section class="page">
    <header class="page-head">
      <h1 class="page-title">文献管理中心</h1>
      <p class="page-subtitle">支持一键导入 arXiv、顶会论文收集和统一文献沉淀。</p>
    </header>

    <!-- Project Management Header -->
    <div class="panel">
      <div class="panel-header">
        <div>
          <h3 class="panel-title">项目管理</h3>
          <p class="status" style="margin-top: 4px;">先创建项目，再点击卡片进入项目文献管理。</p>
        </div>
        <button class="btn" :class="showCreateForm ? 'btn-secondary' : 'btn-primary'" @click="toggleCreateForm">
          <Plus v-if="!showCreateForm" :size="16" />
          {{ showCreateForm ? "收起" : "新建项目" }}
        </button>
      </div>

      <div v-if="showCreateForm" class="create-form">
        <div class="grid-2">
          <div class="field">
            <label for="project-name">项目名称</label>
            <input id="project-name" v-model="newProjectName" class="input" placeholder="例如 多模态检索综述（项目名必须唯一）" />
          </div>
          <div class="field">
            <label for="project-description">项目说明（可选）</label>
            <input id="project-description" v-model="newProjectDescription" class="input" placeholder="记录项目目标、方向等" />
          </div>
        </div>
        <div class="btn-row">
          <button class="btn btn-primary" @click="createProject">创建并进入项目</button>
        </div>
      </div>
      <p v-if="status && !store.selectedProjectId" class="status" :class="{ 'status-error': status.includes('失败'), 'status-success': status.includes('成功') }" style="margin-top: 8px;">{{ status }}</p>
    </div>

    <!-- Project List -->
    <div v-if="store.selectedProjectId === null" class="panel">
      <h3 class="panel-title" style="margin-bottom: 16px;">项目列表</h3>
      <div v-if="store.projects.length" class="project-grid">
        <article
          v-for="project in store.projects"
          :key="project.id"
          class="project-card"
          @click="openProject(project.id)"
        >
          <div class="project-card-body">
            <div class="project-card-icon">
              <FolderOpen :size="20" />
            </div>
            <div class="project-card-text">
              <h4 class="project-name">{{ project.name }}</h4>
              <p class="project-desc">{{ project.description || "暂无项目说明" }}</p>
              <span class="badge badge-primary" style="margin-top: 6px;">
                <FileText :size="10" />
                {{ project.document_count ?? 0 }} 篇文献
              </span>
            </div>
          </div>
          <button class="btn btn-danger btn-sm project-delete" @click.stop="removeProject(project.id)">
            <Trash2 :size="14" />
          </button>
        </article>
      </div>
      <div v-else class="empty-state">
        <FolderOpen :size="48" class="empty-state-icon" />
        <h3>还没有项目</h3>
        <p>请先创建一个项目来开始管理文献</p>
      </div>
    </div>

    <!-- Inside Project -->
    <template v-else>
      <div class="panel project-header-panel">
        <div class="project-header">
          <button class="btn btn-ghost btn-sm" @click="backToProjects">
            <ArrowLeft :size="16" />
            返回
          </button>
          <div class="project-header-info">
            <h3 class="panel-title">{{ currentProject?.name }}</h3>
            <p class="status">{{ currentProject?.description || "暂无项目说明" }}</p>
          </div>
        </div>
      </div>

      <!-- Import -->
      <div class="panel">
        <h3 class="panel-title" style="margin-bottom: 16px;">导入文献</h3>
        <div class="import-row">
          <div class="field" style="flex: 1;">
            <label for="arxiv-input">arXiv ID / URL</label>
            <input id="arxiv-input" v-model="arxivInput" class="input" placeholder="例如 2401.12345 或 https://arxiv.org/abs/2401.12345" />
          </div>
          <button class="btn btn-primary import-btn" :disabled="importRunning" @click="oneClickImportArxiv">
            <Upload :size="16" />
            {{ importRunning ? "导入中..." : "导入到当前项目" }}
          </button>
        </div>

        <div v-if="importRunning || importProgressStep" class="import-progress">
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: `${importProgressPercent}%` }"></div>
          </div>
          <div class="import-progress-text">
            <span class="status">{{ importProgressPercent }}% · {{ importProgressStep || "init" }}</span>
            <span class="status">{{ importProgressMessage || "等待任务状态..." }}</span>
          </div>
        </div>
        <p v-if="status" class="status" :class="{ 'status-error': status.includes('失败'), 'status-success': status.includes('成功') }" style="margin-top: 8px;">{{ status }}</p>
      </div>

      <!-- 替换已有条目的 PDF -->
      <input
        ref="pdfFileInput"
        type="file"
        accept="application/pdf,.pdf"
        class="sr-only-input"
        @change="onPdfFileSelected"
      />
      <input
        ref="newImportPdfInput"
        type="file"
        accept="application/pdf,.pdf"
        class="sr-only-input"
        @change="onNewImportPdfFileSelected"
      />

      <div class="panel">
        <h3 class="panel-title" style="margin-bottom: 12px;">上传 PDF 添加文献</h3>
        <p class="status" style="margin-bottom: 12px;">
          无 arXiv 链接时，直接选择本地 PDF：系统会尽量从文件中推断标题、作者与摘要，并上传全文、生成缩略图与向量索引。列表中仍可「上传 PDF」替换某条文献的全文。
        </p>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="importFromPdfBusy"
          @click="triggerImportFromPdf"
        >
          <FileText :size="16" />
          {{ importFromPdfBusy ? "处理中…" : "选择 PDF 文件" }}
        </button>
      </div>

      <!-- Literature List -->
      <div class="panel">
        <h3 class="panel-title" style="margin-bottom: 16px;">当前项目文献</h3>
        <ul v-if="store.items.length" class="list">
          <li v-for="item in store.items" :key="String(item.id)" class="list-item literature-item">
            <LiteratureThumbnail
              :literature-id="item.id"
              :has-pdf="!!item.pdf_url"
              :cache-bust="`${item.pdf_url || ''}-${item.thumbnail_url || ''}`"
            />
            <div class="literature-main">
              <div class="literature-title-row">
                <BookOpen :size="16" class="literature-icon" />
                <strong>{{ item.title }}</strong>
              </div>
              <p class="status literature-meta">来源：{{ item.source }}<span v-if="item.source_id"> · ID：{{ item.source_id }}</span></p>
              <p v-if="item.authors" class="status literature-meta">作者：{{ item.authors }}</p>
              <p class="status literature-preview">{{ abstractPreview(item.abstract) }}</p>
              <div v-if="item.tags" class="literature-tags">
                <span class="badge badge-accent">{{ item.tags }}</span>
              </div>
            </div>
            <div class="literature-actions" role="toolbar" aria-label="文献操作">
              <button
                type="button"
                class="literature-action-btn"
                title="详情"
                aria-label="查看详情"
                @click="openLiteratureDetail(item.id)"
              >
                <Eye :size="16" stroke-width="2" />
              </button>
              <button
                type="button"
                class="literature-action-btn"
                :title="item.pdf_url ? '替换 PDF' : '上传 PDF'"
                :aria-label="item.pdf_url ? '替换 PDF' : '上传 PDF'"
                @click="triggerPdfUpload(item.id)"
              >
                <Upload :size="16" stroke-width="2" />
              </button>
              <button
                v-if="item.pdf_url"
                type="button"
                class="literature-action-btn literature-action-btn--accent"
                title="阅读 PDF"
                aria-label="阅读 PDF"
                @click="openPdfViewer(item.id, item.title)"
              >
                <FileText :size="16" stroke-width="2" />
              </button>
              <button
                type="button"
                class="literature-action-btn literature-action-btn--danger"
                title="删除文献"
                aria-label="删除文献"
                @click="removeLiterature(item.id)"
              >
                <Trash2 :size="16" stroke-width="2" />
              </button>
            </div>
          </li>
        </ul>
        <div v-else class="empty-state">
          <BookOpen :size="48" class="empty-state-icon" />
          <h3>暂无文献</h3>
          <p>先导入一篇 arXiv 论文试试看</p>
        </div>
      </div>

      <!-- Detail Modal -->
      <div v-if="showDetail && selectedItem" class="overlay" @click.self="closeLiteratureDetail">
        <article class="modal detail-modal">
          <div class="modal-header">
            <h3 style="margin: 0; font-size: 1rem;">{{ selectedItem.title }}</h3>
            <button class="btn btn-ghost btn-icon" @click="closeLiteratureDetail">
              <X :size="18" />
            </button>
          </div>
          <div class="modal-body">
            <div class="detail-thumb-wrap">
              <LiteratureThumbnail
                :literature-id="selectedItem.id"
                :has-pdf="!!selectedItem.pdf_url"
                :cache-bust="`${selectedItem.pdf_url || ''}-${selectedItem.thumbnail_url || ''}`"
              />
              <div class="detail-thumb-actions">
                <button type="button" class="btn btn-secondary btn-sm" @click="triggerPdfUpload(selectedItem.id)">
                  <Upload :size="14" />
                  {{ selectedItem.pdf_url ? "替换 PDF" : "上传 PDF" }}
                </button>
              </div>
            </div>
            <div class="detail-meta-grid">
              <div class="detail-meta-item">
                <span class="detail-meta-label">来源</span>
                <span>{{ selectedItem.source || "未知" }}</span>
              </div>
              <div class="detail-meta-item">
                <span class="detail-meta-label">来源 ID</span>
                <span>{{ selectedItem.source_id || "暂无" }}</span>
              </div>
              <div class="detail-meta-item">
                <span class="detail-meta-label">作者</span>
                <span>{{ selectedItem.authors || "暂无" }}</span>
              </div>
              <div class="detail-meta-item">
                <span class="detail-meta-label">标签</span>
                <span>{{ selectedItem.tags || "暂无" }}</span>
              </div>
            </div>
            <hr class="divider" style="margin: 16px 0;" />
            <h4 style="margin: 0 0 8px; font-size: 0.875rem;">摘要</h4>
            <p class="detail-abstract">{{ selectedItem.abstract || "暂无摘要" }}</p>
          </div>
          <div class="modal-footer">
            <button v-if="selectedItem.pdf_url" class="btn btn-primary btn-sm" @click="openPdfViewer(selectedItem.id, selectedItem.title)">
              <FileText :size="14" />
              阅读 PDF
            </button>
            <button class="btn btn-danger btn-sm" @click="removeLiterature(selectedItem.id)">
              <Trash2 :size="14" />
              删除文献
            </button>
          </div>
        </article>
      </div>

      <!-- PDF Viewer Modal -->
      <div v-if="showPdfViewer" class="overlay" @click.self="closePdfViewer">
        <article class="modal pdf-modal">
          <div class="modal-header">
            <h3 style="margin: 0; font-size: 0.875rem; max-width: 70%;" class="text-truncate">{{ pdfViewerTitle || "PDF 预览" }}</h3>
            <button class="btn btn-ghost btn-icon" @click="closePdfViewer">
              <X :size="18" />
            </button>
          </div>
          <PdfScrollViewer
            v-if="pdfViewerUrl"
            :src="pdfViewerUrl"
            :auth-token="pdfAuthToken()"
          />
        </article>
      </div>
    </template>
  </section>
</template>

<style scoped>
.create-form {
  display: grid;
  gap: 12px;
  padding-top: 4px;
}

/* ─── Project Grid ─── */

.project-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.project-card {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  border: 1px solid var(--surface-border);
  border-radius: var(--radius-lg);
  background: var(--bg-elevated);
  padding: 18px 20px;
  cursor: pointer;
  transition: border-color var(--duration), box-shadow var(--duration), transform var(--duration);
}

.project-card:hover {
  border-color: var(--primary);
  box-shadow: var(--shadow-md);
  transform: translateY(-1px);
}

.project-card-body {
  display: flex;
  gap: 14px;
  min-width: 0;
}

.project-card-icon {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  background: var(--primary-light);
  color: var(--primary);
}

.project-card-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.project-name {
  margin: 0;
  font-size: 0.9375rem;
  font-weight: 700;
  color: var(--text);
}

.project-desc {
  margin: 4px 0 0;
  font-size: 0.8125rem;
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-delete {
  flex-shrink: 0;
  opacity: 0;
  transition: opacity var(--duration);
}

.project-card:hover .project-delete {
  opacity: 1;
}

/* ─── Project Header ─── */

.project-header-panel {
  padding: 16px 24px;
}

.project-header {
  display: flex;
  align-items: center;
  gap: 16px;
}

.project-header-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

/* ─── Import ─── */

.import-row {
  display: flex;
  gap: 12px;
  align-items: flex-end;
}

.import-btn {
  white-space: nowrap;
  height: fit-content;
}

.import-progress {
  margin-top: 16px;
  display: grid;
  gap: 8px;
}

.import-progress-text {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

/* ─── Literature ─── */

.sr-only-input {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.detail-thumb-wrap {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 16px;
}

.detail-thumb-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 4px;
}

.literature-item {
  align-items: flex-start;
  flex-direction: row;
  gap: 16px;
}

.literature-main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.literature-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.literature-icon {
  flex-shrink: 0;
  color: var(--primary);
}

.literature-meta {
  word-break: break-word;
}

.literature-preview {
  color: var(--text-secondary);
  line-height: 1.6;
}

.literature-tags {
  margin-top: 4px;
}

.literature-actions {
  display: inline-flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 2px;
  flex-shrink: 0;
  padding: 3px;
  margin-left: auto;
  border-radius: 10px;
  background: var(--surface-hover);
  border: 1px solid var(--surface-border);
}

.literature-action-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  transition:
    background var(--duration, 0.15s) ease,
    color var(--duration, 0.15s) ease;
}

.literature-action-btn:hover {
  background: var(--surface-hover);
  color: var(--text);
}

.literature-action-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.literature-action-btn--accent {
  color: var(--primary);
}

.literature-action-btn--accent:hover {
  background: var(--primary-light);
  color: var(--primary);
}

.literature-action-btn--danger:hover {
  background: var(--danger-light);
  color: var(--danger);
}

/* ─── Detail Modal ─── */

.detail-modal {
  width: min(720px, 100%);
  max-height: 85vh;
  overflow-y: auto;
}

.detail-meta-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.detail-meta-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 0.8125rem;
}

.detail-meta-label {
  font-size: 0.6875rem;
  font-weight: 600;
  color: var(--text-tertiary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.detail-abstract {
  margin: 0;
  font-size: 0.875rem;
  white-space: pre-wrap;
  line-height: 1.7;
  color: var(--text-secondary);
}

/* ─── PDF Modal ─── */

.pdf-modal {
  width: min(1040px, 100%);
  max-height: 92vh;
  display: flex;
  flex-direction: column;
}

.text-truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 768px) {
  .project-grid {
    grid-template-columns: 1fr;
  }

  .import-row {
    flex-direction: column;
    align-items: stretch;
  }

  .literature-item {
    flex-direction: column;
  }

  .literature-actions {
    width: 100%;
    margin-left: 0;
    justify-content: flex-start;
  }

  .detail-meta-grid {
    grid-template-columns: 1fr;
  }
}
</style>
