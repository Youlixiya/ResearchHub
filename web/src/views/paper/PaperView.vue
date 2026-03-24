<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, watch } from "vue";
import PdfScrollViewer from "../../components/PdfScrollViewer.vue";
import PaperAgentChat from "../../components/PaperAgentChat.vue";
import LaTeXEditor from "../../components/LaTeXEditor.vue";
import {
  ArrowLeft,
  BotMessageSquare,
  Check,
  ChevronDown,
  ChevronRight,
  Download,
  Eye,
  File as FileIcon,
  FilePlus,
  FileText,
  Folder,
  FolderOpen,
  Loader2,
  PenLine,
  Play,
  Plus,
  Save,
  Trash2,
  Upload,
  Users,
  UserPlus,
  X,
} from "lucide-vue-next";
import {
  listTemplates,
  listProjects,
  createProject,
  deleteProject,
  listProjectFiles,
  updateFile,
  createFile,
  deleteFile,
  compileProject,
  uploadFilesToProject,
  uploadProjectZip,
  type PaperTemplate,
  type PaperProject,
  type PaperFile,
} from "../../api/modules/paper";
import {
  listCollaborators,
  inviteCollaborator,
  updateCollaboratorRole,
  removeCollaborator,
  acceptInvitation,
  listMyInvitations,
  type Collaborator,
  type Invitation,
} from "../../api/modules/collaboration";

/* ── State ── */

const templates = ref<PaperTemplate[]>([]);
const projects = ref<PaperProject[]>([]);
const selectedProjectId = ref<number | null>(null);
const files = ref<PaperFile[]>([]);
const activeFileId = ref<number | null>(null);
const editorContent = ref("");
const dirty = ref(false);

const status = ref("");
const statusType = ref<"" | "success" | "error">("");

const showCreateForm = ref(false);
const newProjectName = ref("");
const newProjectDesc = ref("");
const selectedTemplateId = ref<number | null>(null);
const showUploadProject = ref(false);
const uploadProjectName = ref("");
const uploadProjectDesc = ref("");
const uploadProjectFile = ref<File | null>(null);
const creating = ref(false);

const saving = ref(false);
const compiling = ref(false);
const compileLog = ref("");
const showLog = ref(false);
const showPdf = ref(false);
const pdfSrc = ref("");

const showNewFileForm = ref(false);
const newFileName = ref("");

const showUploadFiles = ref(false);
const uploadFileList = ref<File[]>([]);

const showAgentPanel = ref(false);

/* ── Collaboration State ── */
const showCollabPanel = ref(false);
const collaborators = ref<Collaborator[]>([]);
const invitations = ref<Invitation[]>([]);
const inviteEmail = ref("");
const inviteRole = ref<"editor" | "viewer">("editor");
const inviting = ref(false);
const onlineUsers = ref<{ name: string; color: string }[]>([]);
const editorRef = ref<InstanceType<typeof LaTeXEditor> | null>(null);

/* ── Computed ── */

const currentProject = computed(() =>
  projects.value.find((p) => p.id === selectedProjectId.value) ?? null
);
const activeFile = computed(() =>
  files.value.find((f) => f.id === activeFileId.value) ?? null
);
const isOwner = computed(() => currentProject.value?.is_owner !== false);
const collabEnabled = computed(() => collaborators.value.length > 0);

const expandedFolders = ref<Set<string>>(new Set());

interface FileTreeEntry {
  type: "folder" | "file";
  name: string;
  path: string;
  depth: number;
  file?: PaperFile;
  fileCount?: number;
}

const fileTree = computed<FileTreeEntry[]>(() => {
  const folderMap = new Map<string, PaperFile[]>();

  for (const f of files.value) {
    const lastSlash = f.filename.lastIndexOf("/");
    const dir = lastSlash >= 0 ? f.filename.substring(0, lastSlash) : "";
    if (!folderMap.has(dir)) folderMap.set(dir, []);
    folderMap.get(dir)!.push(f);
  }

  const allDirs = new Set<string>();
  for (const dir of folderMap.keys()) {
    if (!dir) continue;
    const parts = dir.split("/");
    let cur = "";
    for (const p of parts) {
      cur = cur ? cur + "/" + p : p;
      allDirs.add(cur);
    }
  }
  const sortedDirs = [...allDirs].sort();

  const entries: FileTreeEntry[] = [];

  const rootFiles = folderMap.get("") || [];
  for (const f of rootFiles.sort((a, b) => {
    if (a.is_main !== b.is_main) return a.is_main ? -1 : 1;
    return a.filename.localeCompare(b.filename);
  })) {
    entries.push({
      type: "file",
      name: f.filename,
      path: f.filename,
      depth: 0,
      file: f,
    });
  }

  for (const dir of sortedDirs) {
    const depth = dir.split("/").length - 1;
    const parentDir = dir.includes("/") ? dir.substring(0, dir.lastIndexOf("/")) : "";
    if (parentDir && !expandedFolders.value.has(parentDir)) continue;

    const dirName = dir.includes("/") ? dir.substring(dir.lastIndexOf("/") + 1) : dir;
    const childCount = [...folderMap.entries()]
      .filter(([k]) => k === dir || k.startsWith(dir + "/"))
      .reduce((sum, [, v]) => sum + v.length, 0);

    entries.push({
      type: "folder",
      name: dirName,
      path: dir,
      depth,
      fileCount: childCount,
    });

    if (expandedFolders.value.has(dir)) {
      const dirFiles = folderMap.get(dir) || [];
      for (const f of dirFiles.sort((a, b) => a.filename.localeCompare(b.filename))) {
        const baseName = f.filename.substring(f.filename.lastIndexOf("/") + 1);
        entries.push({
          type: "file",
          name: baseName,
          path: f.filename,
          depth: depth + 1,
          file: f,
        });
      }
    }
  }

  return entries;
});

function toggleFolder(path: string) {
  if (expandedFolders.value.has(path)) {
    expandedFolders.value.delete(path);
  } else {
    expandedFolders.value.add(path);
  }
  expandedFolders.value = new Set(expandedFolders.value);
}

function expandAllFolders() {
  const dirs = new Set<string>();
  for (const f of files.value) {
    const lastSlash = f.filename.lastIndexOf("/");
    if (lastSlash >= 0) {
      const parts = f.filename.substring(0, lastSlash).split("/");
      let cur = "";
      for (const p of parts) {
        cur = cur ? cur + "/" + p : p;
        dirs.add(cur);
      }
    }
  }
  expandedFolders.value = dirs;
}

const BINARY_PREFIX = "data:application/octet-stream;base64,";

function isBinaryFile(f: PaperFile): boolean {
  return f.content.startsWith(BINARY_PREFIX);
}

/* ── Helpers ── */

function setStatus(msg: string, type: "" | "success" | "error" = "") {
  status.value = msg;
  statusType.value = type;
}

function errorText(err: unknown): string {
  if (typeof err === "object" && err !== null) {
    const axErr = err as { response?: { data?: { detail?: string } }; message?: string };
    return String(axErr.response?.data?.detail ?? axErr.message ?? err);
  }
  return String(err);
}

/* ── Template Fetching ── */

async function fetchTemplates() {
  try {
    templates.value = await listTemplates();
  } catch {
    /* swallow – templates optional at first load */
  }
}

/* ── Project List ── */

async function fetchProjects() {
  try {
    projects.value = await listProjects();
  } catch (e) {
    setStatus(`加载项目失败: ${errorText(e)}`, "error");
  }
}

async function handleCreateProject() {
  if (!newProjectName.value.trim()) {
    setStatus("请输入论文标题", "error");
    return;
  }
  creating.value = true;
  try {
    const proj = await createProject(
      newProjectName.value.trim(),
      newProjectDesc.value.trim(),
      selectedTemplateId.value
    );
    await fetchProjects();
    openProject(proj.id);
    showCreateForm.value = false;
    newProjectName.value = "";
    newProjectDesc.value = "";
    selectedTemplateId.value = null;
    setStatus("论文项目创建成功", "success");
  } catch (e) {
    setStatus(`创建失败: ${errorText(e)}`, "error");
  } finally {
    creating.value = false;
  }
}

async function handleUploadProject() {
  if (!uploadProjectName.value.trim()) {
    setStatus("请输入项目名称", "error");
    return;
  }
  if (!uploadProjectFile.value) {
    setStatus("请选择要上传的文件", "error");
    return;
  }
  creating.value = true;
  try {
    const proj = await uploadProjectZip(
      uploadProjectName.value.trim(),
      uploadProjectDesc.value.trim(),
      uploadProjectFile.value
    );
    await fetchProjects();
    openProject(proj.id);
    showUploadProject.value = false;
    uploadProjectName.value = "";
    uploadProjectDesc.value = "";
    uploadProjectFile.value = null;
    setStatus("项目上传成功", "success");
  } catch (e) {
    setStatus(`上传失败: ${errorText(e)}`, "error");
  } finally {
    creating.value = false;
  }
}

async function handleDeleteProject(id: number) {
  const target = projects.value.find((p) => p.id === id);
  if (!target) return;
  if (!window.confirm(`确认删除论文项目「${target.name}」吗？所有文件将一并删除。`)) return;
  try {
    await deleteProject(id);
    if (selectedProjectId.value === id) backToProjects();
    await fetchProjects();
    setStatus(`已删除项目：${target.name}`, "success");
  } catch (e) {
    setStatus(`删除失败: ${errorText(e)}`, "error");
  }
}

/* ── Open / Close Project ── */

async function openProject(id: number) {
  selectedProjectId.value = id;
  setStatus("");
  compileLog.value = "";
  showLog.value = false;
  showPdf.value = false;
  pdfSrc.value = "";
  await Promise.all([fetchFiles(), fetchCollaborators()]);
}

function backToProjects() {
  selectedProjectId.value = null;
  files.value = [];
  activeFileId.value = null;
  editorContent.value = "";
  dirty.value = false;
  compileLog.value = "";
  showLog.value = false;
  showPdf.value = false;
  pdfSrc.value = "";
  setStatus("");
}

/* ── File Operations ── */

async function fetchFiles() {
  if (!selectedProjectId.value) return;
  try {
    files.value = await listProjectFiles(selectedProjectId.value);
    expandAllFolders();
    const mainFile = files.value.find((f) => f.is_main);
    if (mainFile) selectFile(mainFile.id);
    else if (files.value.length) selectFile(files.value[0].id);
    else activeFileId.value = null;
  } catch (e) {
    setStatus(`加载文件失败: ${errorText(e)}`, "error");
  }
}

function selectFile(fileId: number) {
  if (dirty.value && activeFileId.value !== null) {
    handleSave(true);
  }
  const f = files.value.find((ff) => ff.id === fileId);
  if (!f) return;
  activeFileId.value = f.id;
  editorContent.value = f.content;
  dirty.value = false;
}

async function handleSave(silent = false) {
  if (!selectedProjectId.value || !activeFileId.value) return;
  saving.value = true;
  try {
    const updated = await updateFile(selectedProjectId.value, activeFileId.value, {
      content: editorContent.value,
    });
    const idx = files.value.findIndex((f) => f.id === updated.id);
    if (idx >= 0) files.value[idx] = updated;
    dirty.value = false;
    if (!silent) setStatus("已保存", "success");
  } catch (e) {
    setStatus(`保存失败: ${errorText(e)}`, "error");
  } finally {
    saving.value = false;
  }
}

async function handleCreateFile() {
  if (!selectedProjectId.value || !newFileName.value.trim()) return;
  try {
    const f = await createFile(selectedProjectId.value, newFileName.value.trim());
    files.value.push(f);
    selectFile(f.id);
    newFileName.value = "";
    showNewFileForm.value = false;
    setStatus(`已创建文件: ${f.filename}`, "success");
  } catch (e) {
    setStatus(`创建文件失败: ${errorText(e)}`, "error");
  }
}

async function handleDeleteFile(fileId: number) {
  if (!selectedProjectId.value) return;
  const f = files.value.find((ff) => ff.id === fileId);
  if (!f) return;
  if (!window.confirm(`确认删除文件「${f.filename}」吗？`)) return;
  try {
    await deleteFile(selectedProjectId.value, fileId);
    files.value = files.value.filter((ff) => ff.id !== fileId);
    if (activeFileId.value === fileId) {
      const next = files.value[0];
      if (next) selectFile(next.id);
      else {
        activeFileId.value = null;
        editorContent.value = "";
      }
    }
    setStatus(`已删除: ${f.filename}`, "success");
  } catch (e) {
    setStatus(`删除失败: ${errorText(e)}`, "error");
  }
}

async function handleUploadFiles() {
  if (!selectedProjectId.value || !uploadFileList.value.length) return;
  try {
    const created = await uploadFilesToProject(selectedProjectId.value, uploadFileList.value);
    files.value.push(...created);
    uploadFileList.value = [];
    showUploadFiles.value = false;
    setStatus(`已上传 ${created.length} 个文件`, "success");
  } catch (e) {
    setStatus(`上传失败: ${errorText(e)}`, "error");
  }
}

function onUploadChange(e: Event) {
  const input = e.target as HTMLInputElement;
  if (input.files) uploadFileList.value = Array.from(input.files);
}

function onProjectUploadChange(e: Event) {
  const input = e.target as HTMLInputElement;
  if (input.files?.[0]) uploadProjectFile.value = input.files[0];
}

/* ── Compile ── */

async function handleCompile() {
  if (!selectedProjectId.value) return;
  if (dirty.value) await handleSave(true);
  compiling.value = true;
  compileLog.value = "";
  showLog.value = false;
  setStatus("正在编译...", "");
  try {
    const result = await compileProject(selectedProjectId.value);
    compileLog.value = result.log;
    if (result.success) {
      setStatus("编译成功", "success");
      await loadPdfPreview();
    } else {
      setStatus("编译失败，请查看日志", "error");
      showLog.value = true;
      showPdf.value = false;
    }
  } catch (e) {
    setStatus(`编译请求失败: ${errorText(e)}`, "error");
    compileLog.value = errorText(e);
    showLog.value = true;
  } finally {
    compiling.value = false;
  }
}

async function loadPdfPreview() {
  if (!selectedProjectId.value) return;
  pdfSrc.value = `/api/v1/paper/projects/${selectedProjectId.value}/pdf`;
  showPdf.value = true;
  showLog.value = false;
}

async function downloadPdf() {
  if (!selectedProjectId.value) return;
  try {
    const token = localStorage.getItem("access_token");
    const resp = await fetch(`/api/v1/paper/projects/${selectedProjectId.value}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${currentProject.value?.name || "paper"}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) {
    setStatus(`PDF 下载失败: ${errorText(e)}`, "error");
  }
}

function pdfAuthToken(): string {
  return localStorage.getItem("access_token") || "";
}

/* ── Keyboard Shortcut ── */

function onEditorKeydown(e: KeyboardEvent) {
  if ((e.metaKey || e.ctrlKey) && e.key === "s") {
    e.preventDefault();
    handleSave();
  }
}

/* ── Agent file change handler ── */

async function onAgentFileChanged(_filename: string, _action: string) {
  await fetchFiles();
  if (activeFileId.value) {
    const f = files.value.find((ff) => ff.id === activeFileId.value);
    if (f) {
      editorContent.value = f.content;
      dirty.value = false;
    }
  }
}

async function onAgentCompileFinished(payload: { success: boolean }) {
  if (!selectedProjectId.value) return;
  if (payload.success) {
    setStatus("Agent 已编译成功", "success");
    await loadPdfPreview();
    return;
  }
  setStatus("Agent 编译失败，正在拉取日志…", "error");
  compiling.value = true;
  try {
    const result = await compileProject(selectedProjectId.value);
    compileLog.value = result.log;
    showLog.value = true;
    showPdf.value = false;
  } catch (e) {
    setStatus(`拉取编译日志失败: ${errorText(e)}`, "error");
  } finally {
    compiling.value = false;
  }
}

/* ── Collaboration ── */

async function fetchCollaborators() {
  if (!selectedProjectId.value) return;
  try {
    collaborators.value = await listCollaborators(selectedProjectId.value);
  } catch { /* swallow */ }
}

async function fetchInvitations() {
  try {
    invitations.value = await listMyInvitations();
  } catch { /* swallow */ }
}

async function handleInvite() {
  if (!selectedProjectId.value || !inviteEmail.value.trim()) return;
  inviting.value = true;
  try {
    await inviteCollaborator(selectedProjectId.value, inviteEmail.value.trim(), inviteRole.value);
    inviteEmail.value = "";
    await fetchCollaborators();
    setStatus("邀请已发送", "success");
  } catch (e) {
    setStatus(`邀请失败: ${errorText(e)}`, "error");
  } finally {
    inviting.value = false;
  }
}

async function handleChangeRole(collabId: number, role: "editor" | "viewer") {
  if (!selectedProjectId.value) return;
  try {
    await updateCollaboratorRole(selectedProjectId.value, collabId, role);
    await fetchCollaborators();
  } catch (e) {
    setStatus(`更新角色失败: ${errorText(e)}`, "error");
  }
}

async function handleRemoveCollaborator(collabId: number) {
  if (!selectedProjectId.value) return;
  if (!window.confirm("确认移除该协作者？")) return;
  try {
    await removeCollaborator(selectedProjectId.value, collabId);
    await fetchCollaborators();
    setStatus("已移除协作者", "success");
  } catch (e) {
    setStatus(`移除失败: ${errorText(e)}`, "error");
  }
}

async function handleAcceptInvitation(inv: Invitation) {
  try {
    await acceptInvitation(inv.project_id, inv.id);
    await fetchInvitations();
    await fetchProjects();
    setStatus(`已接受邀请，可以访问项目「${inv.project_name}」`, "success");
  } catch (e) {
    setStatus(`接受邀请失败: ${errorText(e)}`, "error");
  }
}

function updateOnlineUsers() {
  const awareness = editorRef.value?.getAwareness?.();
  if (!awareness) {
    onlineUsers.value = [];
    return;
  }
  const states = awareness.getStates();
  const users: { name: string; color: string }[] = [];
  states.forEach((state: any, clientId: number) => {
    if (clientId !== awareness.clientID && state.user) {
      users.push({ name: state.user.name, color: state.user.color });
    }
  });
  onlineUsers.value = users;
}

let awarenessInterval: ReturnType<typeof setInterval> | null = null;

function startAwarenessPolling() {
  stopAwarenessPolling();
  awarenessInterval = setInterval(updateOnlineUsers, 2000);
}

function stopAwarenessPolling() {
  if (awarenessInterval) {
    clearInterval(awarenessInterval);
    awarenessInterval = null;
  }
  onlineUsers.value = [];
}

/* ── Lifecycle ── */

onMounted(async () => {
  await Promise.all([fetchTemplates(), fetchProjects(), fetchInvitations()]);
});

onBeforeUnmount(() => {
  stopAwarenessPolling();
});

watch(collabEnabled, (val) => {
  if (val) startAwarenessPolling();
  else stopAwarenessPolling();
});
</script>

<template>
  <section class="page paper-page" :class="{ 'editor-mode': selectedProjectId !== null }">
    <header v-if="selectedProjectId === null" class="page-head">
      <h1 class="page-title">论文编写中心</h1>
      <p class="page-subtitle">选择会议模版创建论文项目，在线编辑 LaTeX 并编译为 PDF。</p>
    </header>

    <!-- ═══════════ Project List Mode ═══════════ -->
    <template v-if="selectedProjectId === null">

      <!-- Create Project Panel -->
      <div class="panel">
        <div class="panel-header">
          <div class="panel-header-left">
            <div class="panel-icon" style="background: #FFFBEB; color: #D97706;">
              <PenLine :size="18" />
            </div>
            <h3 class="panel-title">论文项目</h3>
          </div>
          <button
            class="btn"
            :class="showCreateForm ? 'btn-secondary' : 'btn-primary'"
            @click="showCreateForm = !showCreateForm; setStatus('')"
          >
            <Plus v-if="!showCreateForm" :size="16" />
            {{ showCreateForm ? "收起" : "新建项目" }}
          </button>
        </div>

        <div v-if="showCreateForm" class="create-section">
          <div class="grid-2">
            <div class="field">
              <label>论文标题</label>
              <input v-model="newProjectName" class="input" placeholder="例如：多模态大模型综述" />
            </div>
            <div class="field">
              <label>项目说明（可选）</label>
              <input v-model="newProjectDesc" class="input" placeholder="记录研究方向、备注等" />
            </div>
          </div>

          <!-- Template Selection -->
          <div class="field">
            <label>选择 LaTeX 模版</label>
            <div class="template-grid">
              <button
                v-for="tpl in templates"
                :key="tpl.id"
                class="template-card"
                :class="{ selected: selectedTemplateId === tpl.id }"
                @click="selectedTemplateId = selectedTemplateId === tpl.id ? null : tpl.id"
              >
                <div class="template-card-top">
                  <span class="template-badge" :class="{ builtin: tpl.is_builtin }">
                    {{ tpl.conference }}
                  </span>
                  <Check v-if="selectedTemplateId === tpl.id" :size="14" class="template-check" />
                </div>
                <strong class="template-name">{{ tpl.name }}</strong>
                <p class="template-desc">{{ tpl.description }}</p>
              </button>
            </div>
          </div>

          <div class="btn-row">
            <button class="btn btn-primary" :disabled="creating" @click="handleCreateProject">
              <Plus :size="14" />
              {{ creating ? "创建中..." : "创建论文项目" }}
            </button>
          </div>
        </div>

        <!-- Upload Project Panel -->
        <div class="panel" style="margin-top: -4px;">
          <div class="panel-header">
            <div class="panel-header-left">
              <div class="panel-icon" style="background: #EFF6FF; color: #1E40AF;">
                <Upload :size="18" />
              </div>
              <div>
                <h3 class="panel-title">上传已有项目</h3>
                <p class="status" style="margin-top:2px;">上传 .zip 压缩包或单个 .tex 文件，直接创建论文项目。</p>
              </div>
            </div>
            <button
              class="btn"
              :class="showUploadProject ? 'btn-secondary' : 'btn-primary'"
              @click="showUploadProject = !showUploadProject"
            >
              <Upload v-if="!showUploadProject" :size="16" />
              {{ showUploadProject ? "收起" : "上传项目" }}
            </button>
          </div>

          <div v-if="showUploadProject" class="create-section">
            <div class="grid-2">
              <div class="field">
                <label>项目名称</label>
                <input v-model="uploadProjectName" class="input" placeholder="例如：My CVPR Paper" />
              </div>
              <div class="field">
                <label>项目说明（可选）</label>
                <input v-model="uploadProjectDesc" class="input" placeholder="备注信息" />
              </div>
            </div>
            <div class="field">
              <label>上传文件（.zip 压缩包或 .tex 文件）</label>
              <input type="file" accept=".zip,.tex" class="input" @change="onProjectUploadChange" />
            </div>
            <div class="btn-row">
              <button class="btn btn-primary" :disabled="creating || !uploadProjectFile" @click="handleUploadProject">
                <Upload :size="14" />
                {{ creating ? "上传中..." : "上传并创建项目" }}
              </button>
            </div>
          </div>
        </div>

        <p v-if="status" class="status" :class="{ 'status-success': statusType === 'success', 'status-error': statusType === 'error' }" style="margin-top: 8px;">
          {{ status }}
        </p>
      </div>

      <!-- Invitations Banner -->
      <div v-if="invitations.length" class="panel invitation-banner">
        <h4 style="margin:0 0 10px;font-size:0.875rem;"><UserPlus :size="16" /> 待处理的协作邀请</h4>
        <div v-for="inv in invitations" :key="inv.id" class="invitation-item">
          <div class="invitation-info">
            <strong>{{ inv.project_name }}</strong>
            <span class="invitation-meta">来自 {{ inv.inviter_name }} · {{ inv.role === 'editor' ? '编辑者' : '查看者' }}</span>
          </div>
          <button class="btn btn-primary btn-sm" @click="handleAcceptInvitation(inv)">
            <Check :size="14" />
            接受
          </button>
        </div>
      </div>

      <!-- Project Cards Grid -->
      <div class="panel">
        <h3 class="panel-title" style="margin-bottom: 16px;">项目列表</h3>
        <div v-if="projects.length" class="project-grid">
          <article
            v-for="proj in projects"
            :key="proj.id"
            class="project-card"
            @click="openProject(proj.id)"
          >
            <div class="project-card-body">
              <div class="project-card-icon" :style="proj.is_owner === false ? 'background:#EFF6FF;color:#1E40AF;' : ''">
                <Users v-if="proj.is_owner === false" :size="20" />
                <FileText v-else :size="20" />
              </div>
              <div class="project-card-text">
                <h4 class="project-name">{{ proj.name }}</h4>
                <p class="project-desc">{{ proj.description || "暂无说明" }}</p>
                <div class="project-meta">
                  <span v-if="proj.is_owner === false" class="badge badge-info">
                    <Users :size="10" />
                    协作项目
                  </span>
                  <span v-if="proj.template_name" class="badge badge-accent">
                    {{ proj.template_name }}
                  </span>
                  <span class="badge badge-primary">
                    <FileIcon :size="10" />
                    {{ proj.file_count }} 个文件
                  </span>
                </div>
              </div>
            </div>
            <button v-if="proj.is_owner !== false" class="btn btn-danger btn-sm project-delete" @click.stop="handleDeleteProject(proj.id)">
              <Trash2 :size="14" />
            </button>
          </article>
        </div>
        <div v-else class="empty-state">
          <FolderOpen :size="48" class="empty-state-icon" />
          <h3>还没有论文项目</h3>
          <p>点击上方「新建项目」开始写作</p>
        </div>
      </div>
    </template>

    <!-- ═══════════ Editor Mode ═══════════ -->
    <template v-else>

      <!-- Project Header -->
      <div class="panel editor-header-panel">
        <div class="editor-header">
          <button class="btn btn-ghost btn-sm" @click="backToProjects">
            <ArrowLeft :size="16" />
            返回
          </button>
          <div class="editor-header-info">
            <h3 class="panel-title">{{ currentProject?.name }}</h3>
            <span v-if="currentProject?.template_name" class="badge badge-accent" style="margin-left:8px;">
              {{ currentProject.template_name }}
            </span>
            <!-- Online Users -->
            <div v-if="onlineUsers.length" class="online-users" style="margin-left:12px;">
              <div
                v-for="(u, idx) in onlineUsers"
                :key="idx"
                class="online-avatar"
                :style="{ background: u.color, zIndex: onlineUsers.length - idx }"
                :title="u.name"
              >{{ u.name[0].toUpperCase() }}</div>
              <span class="online-label">{{ onlineUsers.length }} 人在线</span>
            </div>
          </div>
          <div class="editor-header-actions">
            <button class="btn btn-secondary btn-sm" @click="showUploadFiles = !showUploadFiles">
              <Upload :size="14" />
              上传文件
            </button>
            <button class="btn btn-secondary btn-sm" @click="showNewFileForm = !showNewFileForm">
              <FilePlus :size="14" />
              新建文件
            </button>
            <button class="btn btn-primary btn-sm" :disabled="saving" @click="handleSave()">
              <Save :size="14" />
              {{ saving ? "保存中..." : "保存" }}
            </button>
            <button class="btn btn-accent btn-sm" :disabled="compiling" @click="handleCompile">
              <Loader2 v-if="compiling" :size="14" class="spin" />
              <Play v-else :size="14" />
              {{ compiling ? "编译中..." : "编译" }}
            </button>
            <button
              class="btn btn-sm"
              :class="showCollabPanel ? 'btn-primary' : 'btn-secondary'"
              @click="showCollabPanel = !showCollabPanel"
            >
              <Users :size="14" />
              协作者
              <span v-if="collaborators.length" class="collab-count">{{ collaborators.length }}</span>
            </button>
            <button
              class="btn btn-sm"
              :class="showAgentPanel ? 'btn-primary' : 'btn-secondary'"
              @click="showAgentPanel = !showAgentPanel"
            >
              <BotMessageSquare :size="14" />
              AI 助手
            </button>
          </div>
        </div>

        <!-- Upload Files Mini-form -->
        <div v-if="showUploadFiles" class="mini-form">
          <input type="file" multiple accept=".tex,.bib,.sty,.cls,.bst,.png,.jpg,.pdf,.eps" class="input" @change="onUploadChange" />
          <button class="btn btn-primary btn-sm" :disabled="!uploadFileList.length" @click="handleUploadFiles">
            上传
          </button>
          <button class="btn btn-ghost btn-sm" @click="showUploadFiles = false; uploadFileList = []">取消</button>
        </div>

        <!-- New File Mini-form -->
        <div v-if="showNewFileForm" class="mini-form">
          <input v-model="newFileName" class="input" style="max-width:300px;" placeholder="文件名，例如 appendix.tex" @keydown.enter="handleCreateFile" />
          <button class="btn btn-primary btn-sm" @click="handleCreateFile">创建</button>
          <button class="btn btn-ghost btn-sm" @click="showNewFileForm = false; newFileName = ''">取消</button>
        </div>

        <!-- Collaboration Panel -->
        <div v-if="showCollabPanel" class="collab-panel">
          <div class="collab-panel-header">
            <h4><Users :size="16" /> 协作者管理</h4>
            <button class="btn btn-ghost btn-sm" @click="showCollabPanel = false"><X :size="14" /></button>
          </div>

          <!-- Invite Form (owner only) -->
          <div v-if="isOwner" class="collab-invite-form">
            <input
              v-model="inviteEmail"
              class="input"
              placeholder="输入邮箱邀请协作者"
              style="flex:1;"
              @keydown.enter="handleInvite"
            />
            <select v-model="inviteRole" class="input" style="width:100px;">
              <option value="editor">编辑者</option>
              <option value="viewer">查看者</option>
            </select>
            <button class="btn btn-primary btn-sm" :disabled="inviting || !inviteEmail.trim()" @click="handleInvite">
              <UserPlus :size="14" />
              {{ inviting ? "..." : "邀请" }}
            </button>
          </div>

          <!-- Collaborator List -->
          <div class="collab-list">
            <div v-if="!collaborators.length" class="collab-empty">
              暂无协作者，输入邮箱邀请团队成员
            </div>
            <div v-for="c in collaborators" :key="c.id" class="collab-item">
              <div class="collab-avatar">{{ (c.full_name || c.email)[0].toUpperCase() }}</div>
              <div class="collab-info">
                <span class="collab-name">{{ c.full_name || c.email }}</span>
                <span class="collab-email">{{ c.email }}</span>
              </div>
              <span class="badge" :class="c.status === 'pending' ? 'badge-warning' : 'badge-primary'">
                {{ c.status === 'pending' ? '待接受' : (c.role === 'editor' ? '编辑者' : '查看者') }}
              </span>
              <template v-if="isOwner">
                <select
                  v-if="c.status === 'accepted'"
                  :value="c.role"
                  class="input collab-role-select"
                  @change="handleChangeRole(c.id, ($event.target as HTMLSelectElement).value as 'editor' | 'viewer')"
                >
                  <option value="editor">编辑者</option>
                  <option value="viewer">查看者</option>
                </select>
                <button class="btn btn-danger btn-sm" title="移除" @click="handleRemoveCollaborator(c.id)">
                  <X :size="12" />
                </button>
              </template>
            </div>
          </div>
        </div>

        <p v-if="status" class="status" :class="{ 'status-success': statusType === 'success', 'status-error': statusType === 'error' }" style="margin-top:8px;">
          {{ status }}
        </p>
      </div>

      <!-- Editor Layout -->
      <div
        class="editor-layout"
        :class="{ 'with-agent': showAgentPanel && selectedProjectId }"
      >

        <!-- File Sidebar -->
        <aside class="file-sidebar panel">
          <h4 class="sidebar-title">文件列表</h4>
          <ul class="file-list">
            <li
              v-for="entry in fileTree"
              :key="entry.path"
              :class="[
                entry.type === 'folder' ? 'folder-item' : 'file-item',
                { active: entry.type === 'file' && activeFileId === entry.file?.id }
              ]"
              :style="{ paddingLeft: (12 + entry.depth * 16) + 'px' }"
              @click="entry.type === 'folder' ? toggleFolder(entry.path) : selectFile(entry.file!.id)"
            >
              <div class="file-item-info">
                <template v-if="entry.type === 'folder'">
                  <ChevronDown v-if="expandedFolders.has(entry.path)" :size="12" class="folder-chevron" />
                  <ChevronRight v-else :size="12" class="folder-chevron" />
                  <FolderOpen v-if="expandedFolders.has(entry.path)" :size="14" class="folder-icon" />
                  <Folder v-else :size="14" class="folder-icon" />
                  <span class="file-name">{{ entry.name }}</span>
                  <span class="badge badge-primary" style="font-size:0.575rem;padding:1px 5px;">{{ entry.fileCount }}</span>
                </template>
                <template v-else>
                  <FileIcon :size="14" />
                  <span class="file-name">{{ entry.name }}</span>
                  <span v-if="entry.file?.is_main" class="badge badge-primary" style="font-size:0.575rem;padding:1px 5px;">main</span>
                  <span v-if="entry.file && isBinaryFile(entry.file)" class="badge badge-warning" style="font-size:0.575rem;padding:1px 5px;">bin</span>
                </template>
              </div>
              <button
                v-if="entry.type === 'file'"
                class="file-delete-btn"
                @click.stop="handleDeleteFile(entry.file!.id)"
                title="删除文件"
              >
                <X :size="12" />
              </button>
            </li>
          </ul>
          <div v-if="!files.length" class="empty-state" style="padding:24px 12px;">
            <p>暂无文件</p>
          </div>
        </aside>

        <!-- Code Editor + Preview -->
        <div class="editor-main">
          <div class="editor-tabs">
            <button class="tab" :class="{ active: !showPdf && !showLog }" @click="showPdf = false; showLog = false">
              <PenLine :size="14" />
              编辑器
            </button>
            <button v-if="compileLog" class="tab" :class="{ active: showLog }" @click="showLog = true; showPdf = false">
              <FileText :size="14" />
              编译日志
            </button>
            <button v-if="pdfSrc" class="tab" :class="{ active: showPdf }" @click="showPdf = true; showLog = false">
              <Eye :size="14" />
              PDF 预览
            </button>
            <button v-if="pdfSrc" class="btn btn-ghost btn-sm" style="margin-left:auto;" @click="downloadPdf">
              <Download :size="14" />
              下载 PDF
            </button>
          </div>

          <!-- Editor Area -->
          <div v-show="!showPdf && !showLog" class="code-editor-wrap">
            <div v-if="activeFile && isBinaryFile(activeFile)" class="editor-placeholder">
              <FileIcon :size="48" style="opacity:0.3;" />
              <p><strong>{{ activeFile.filename }}</strong></p>
              <p>二进制文件（图片/PDF 等），不支持在线编辑</p>
            </div>
            <LaTeXEditor
              v-else-if="activeFile"
              ref="editorRef"
              v-model="editorContent"
              :readonly="false"
              :file-id="activeFileId"
              :project-id="selectedProjectId"
              :collaboration-enabled="collabEnabled"
              @save="handleSave()"
              @dirty="dirty = true"
            />
            <div v-else class="editor-placeholder">
              <FileText :size="48" style="opacity:0.3;" />
              <p>选择一个文件开始编辑</p>
            </div>
          </div>

          <!-- Compile Log -->
          <div v-if="showLog" class="log-viewer">
            <pre class="code-block">{{ compileLog || "暂无编译日志" }}</pre>
          </div>

          <!-- PDF Preview -->
          <div v-if="showPdf && pdfSrc" class="pdf-preview-wrap">
            <PdfScrollViewer :src="pdfSrc" :auth-token="pdfAuthToken()" />
          </div>
        </div>

        <!-- Agent：v-show 保持挂载，关闭侧栏后对话与进行中的流式请求不丢失；display:none 不占 grid 列 -->
        <div
          v-if="selectedProjectId"
          v-show="showAgentPanel"
          class="agent-panel-slot"
        >
          <PaperAgentChat
            :project-id="selectedProjectId"
            @file-changed="onAgentFileChanged"
            @compile-finished="onAgentCompileFinished"
            @close="showAgentPanel = false"
          />
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.paper-page {
  gap: 20px;
}

.paper-page.editor-mode {
  padding: 12px 16px;
  gap: 10px;
  height: 100%;
  overflow: hidden;
  display: flex !important;
  flex-direction: column;
}

/* ─── Panel Header ─── */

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

/* ─── Create Section ─── */

.create-section {
  display: grid;
  gap: 16px;
  padding-top: 4px;
}

/* ─── Template Grid ─── */

.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}

.template-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 14px 16px;
  border: 2px solid var(--surface-border);
  border-radius: var(--radius-lg);
  background: var(--bg-elevated);
  cursor: pointer;
  text-align: left;
  font-family: inherit;
  transition: border-color var(--duration), box-shadow var(--duration), transform var(--duration);
}

.template-card:hover {
  border-color: #CBD5E1;
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}

.template-card.selected {
  border-color: var(--primary);
  background: var(--primary-surface);
  box-shadow: 0 0 0 3px rgba(30, 64, 175, 0.1);
}

.template-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.template-badge {
  font-size: 0.6875rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--surface-active);
  color: var(--text-secondary);
}

.template-badge.builtin {
  background: var(--primary-light);
  color: var(--primary);
}

.template-check {
  color: var(--primary);
}

.template-name {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--text);
}

.template-desc {
  margin: 0;
  font-size: 0.75rem;
  color: var(--text-secondary);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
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
  background: #FFFBEB;
  color: #D97706;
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

.project-meta {
  display: flex;
  gap: 6px;
  margin-top: 8px;
  flex-wrap: wrap;
}

.project-delete {
  flex-shrink: 0;
  opacity: 0;
  transition: opacity var(--duration);
}

.project-card:hover .project-delete {
  opacity: 1;
}

/* ─── Editor Header ─── */

.editor-header-panel {
  padding: 10px 16px;
  flex-shrink: 0;
}

.editor-header {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.editor-header-info {
  display: flex;
  align-items: center;
  flex: 1;
  min-width: 0;
}

.editor-header-actions {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.mini-form {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--surface-border);
}

/* ─── Editor Layout ─── */

.editor-layout {
  display: grid;
  grid-template-columns: 220px 1fr;
  grid-template-rows: 1fr;
  gap: 12px;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.editor-layout.with-agent {
  grid-template-columns: 220px 1fr 420px;
}

.agent-panel-slot {
  min-height: 0;
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* ─── File Sidebar ─── */

.file-sidebar {
  padding: 12px;
  overflow-y: auto;
  min-height: 0;
}

.sidebar-title {
  margin: 0 0 12px;
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--text-secondary);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.file-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 1px;
}

.file-item,
.folder-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  padding: 6px 10px;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background var(--duration);
  font-size: 0.8125rem;
}

.file-item:hover,
.folder-item:hover {
  background: var(--surface-hover);
}

.file-item.active {
  background: var(--primary-light);
  color: var(--primary);
  font-weight: 600;
}

.folder-item {
  font-weight: 600;
  color: var(--text-secondary);
}

.folder-item:hover {
  color: var(--text);
}

.folder-chevron {
  flex-shrink: 0;
  color: var(--text-tertiary);
}

.folder-icon {
  flex-shrink: 0;
  color: #D97706;
}

.file-item-info {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
}

.file-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-delete-btn {
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--text-tertiary);
  cursor: pointer;
  opacity: 0;
  transition: opacity var(--duration), color var(--duration), background var(--duration);
}

.file-item:hover .file-delete-btn {
  opacity: 1;
}

.file-delete-btn:hover {
  background: var(--danger-light);
  color: var(--danger);
}

/* ─── Editor Main ─── */

.editor-main {
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border: 1px solid var(--surface-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
  min-height: 0;
}

.editor-tabs {
  display: flex;
  align-items: center;
  gap: 0;
  border-bottom: 1px solid var(--surface-border);
  padding: 0 8px;
  background: var(--bg);
}

.tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 10px 16px;
  border: none;
  border-bottom: 2px solid transparent;
  background: none;
  font-size: 0.8125rem;
  font-weight: 600;
  font-family: inherit;
  color: var(--text-secondary);
  cursor: pointer;
  transition: color var(--duration), border-color var(--duration);
}

.tab:hover {
  color: var(--text);
}

.tab.active {
  color: var(--primary);
  border-bottom-color: var(--primary);
}

/* ─── Code Editor ─── */

.code-editor-wrap {
  flex: 1;
  display: flex;
  min-height: 0;
}

.code-editor {
  flex: 1;
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  padding: 20px 24px;
  font-family: "JetBrains Mono", "Fira Code", "Cascadia Code", "SF Mono", "Consolas", monospace;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text);
  background: var(--bg-elevated);
  tab-size: 2;
  white-space: pre;
  overflow: auto;
}

.code-editor::placeholder {
  color: var(--text-tertiary);
}

.editor-placeholder {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: var(--text-tertiary);
  font-size: 0.875rem;
}

/* ─── Log Viewer ─── */

.log-viewer {
  flex: 1;
  overflow: auto;
  padding: 16px;
  background: var(--bg);
}

.log-viewer .code-block {
  white-space: pre-wrap;
  word-break: break-all;
  font-size: 0.75rem;
  max-height: none;
}

/* ─── PDF Preview ─── */

.pdf-preview-wrap {
  flex: 1;
  display: flex;
  min-height: 0;
}

/* ─── Online Users ─── */

.online-users {
  display: flex;
  align-items: center;
  gap: 2px;
}

.online-avatar {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 0.6875rem;
  font-weight: 700;
  border: 2px solid var(--bg-elevated);
  margin-left: -6px;
  flex-shrink: 0;
}

.online-avatar:first-child {
  margin-left: 0;
}

.online-label {
  font-size: 0.75rem;
  color: var(--text-secondary);
  margin-left: 6px;
  white-space: nowrap;
}

/* ─── Collaboration Panel ─── */

.collab-panel {
  margin-top: 10px;
  padding-top: 12px;
  border-top: 1px solid var(--surface-border);
}

.collab-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.collab-panel-header h4 {
  margin: 0;
  font-size: 0.8125rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--text);
}

.collab-invite-form {
  display: flex;
  gap: 6px;
  margin-bottom: 10px;
  align-items: center;
}

.collab-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 200px;
  overflow-y: auto;
}

.collab-empty {
  font-size: 0.8125rem;
  color: var(--text-tertiary);
  padding: 8px 0;
}

.collab-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: var(--radius-md);
  background: var(--surface);
}

.collab-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--primary-light);
  color: var(--primary);
  font-size: 0.75rem;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.collab-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.collab-name {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.collab-email {
  font-size: 0.6875rem;
  color: var(--text-tertiary);
}

.collab-role-select {
  width: 80px;
  font-size: 0.75rem;
  padding: 2px 4px;
}

.collab-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  border-radius: 9px;
  background: rgba(255,255,255,0.2);
  font-size: 0.6875rem;
  font-weight: 700;
}

.badge-info {
  background: #DBEAFE;
  color: #1E40AF;
}

.badge-warning {
  background: #FEF3C7;
  color: #92400E;
}

/* ─── Invitation Banner ─── */

.invitation-banner {
  border: 2px solid var(--primary-light);
  background: var(--primary-surface, #F8FAFF);
}

.invitation-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 12px;
  background: var(--bg-elevated);
  border-radius: var(--radius-md);
  margin-bottom: 6px;
}

.invitation-item:last-child {
  margin-bottom: 0;
}

.invitation-info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.invitation-info strong {
  font-size: 0.875rem;
  color: var(--text);
}

.invitation-meta {
  font-size: 0.75rem;
  color: var(--text-secondary);
}

/* ─── Spin ─── */

@keyframes spin {
  to { transform: rotate(360deg); }
}

.spin {
  animation: spin 1s linear infinite;
}

/* ─── Responsive ─── */

@media (max-width: 1024px) {
  .template-grid {
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  }
}

@media (max-width: 768px) {
  .project-grid {
    grid-template-columns: 1fr;
  }

  .editor-layout {
    grid-template-columns: 1fr;
  }

  .editor-layout.with-agent {
    grid-template-columns: 1fr;
  }

  .file-sidebar {
    max-height: 160px;
  }

  .editor-header-actions {
    width: 100%;
    justify-content: flex-start;
  }

  .paper-page.editor-mode {
    height: auto;
    overflow: auto;
  }

  /* 窄屏下助手在第三行，不设上限会再次按内容撑满整页、无内部滚动 */
  .agent-panel-slot {
    max-height: min(420px, 55vh);
  }
}
</style>
