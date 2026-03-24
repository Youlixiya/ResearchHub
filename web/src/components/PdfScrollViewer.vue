<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from "vue";
import { GlobalWorkerOptions, getDocument } from "pdfjs-dist/legacy/build/pdf.mjs";
import pdfWorkerUrl from "pdfjs-dist/legacy/build/pdf.worker.min.mjs?url";
import { Minus, Plus, RotateCcw } from "lucide-vue-next";

GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

const props = defineProps<{
  src: string;
  authToken?: string;
}>();

const stageRef = ref<HTMLDivElement | null>(null);
const loading = ref(false);
const errorMsg = ref("");
const scale = ref(1.1);
const totalPages = ref(0);
const pageNumbers = ref<number[]>([]);

let pdfDoc: any = null;
let renderTasks: any[] = [];

async function loadPdf() {
  cleanup();
  if (!props.src) return;
  loading.value = true;
  errorMsg.value = "";

  try {
    const headers: Record<string, string> = {};
    if (props.authToken) headers.Authorization = `Bearer ${props.authToken}`;
    const resp = await fetch(props.src, { headers });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = new Uint8Array(await resp.arrayBuffer());

    pdfDoc = await getDocument({ data }).promise;
    totalPages.value = pdfDoc.numPages;
    pageNumbers.value = Array.from({ length: pdfDoc.numPages }, (_, i) => i + 1);

    loading.value = false;
    await nextTick();
    await new Promise((r) => requestAnimationFrame(r));
    await renderAllPages();
  } catch (e: any) {
    errorMsg.value = `PDF 加载失败: ${e?.message || e}`;
    loading.value = false;
  }
}

async function renderAllPages() {
  if (!pdfDoc || !stageRef.value) return;
  cancelRenders();

  const canvases = stageRef.value.querySelectorAll<HTMLCanvasElement>(".pdf-page-canvas");
  const ratio = window.devicePixelRatio || 1;

  for (let i = 0; i < canvases.length; i++) {
    const canvas = canvases[i];
    const page = await pdfDoc.getPage(i + 1);
    const viewport = page.getViewport({ scale: scale.value });

    canvas.width = Math.floor(viewport.width * ratio);
    canvas.height = Math.floor(viewport.height * ratio);
    canvas.style.width = `${Math.floor(viewport.width)}px`;
    canvas.style.height = `${Math.floor(viewport.height)}px`;

    const ctx = canvas.getContext("2d");
    if (!ctx) continue;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const task = page.render({
      canvasContext: ctx,
      viewport,
      transform: ratio === 1 ? undefined : [ratio, 0, 0, ratio, 0, 0],
    });
    renderTasks.push(task);
    try {
      await task.promise;
    } catch (e: any) {
      if (!String(e).includes("RenderingCancelled")) console.warn(e);
    }
  }
}

async function changeScale(delta: number) {
  const next = Math.round((scale.value + delta) * 100) / 100;
  if (next < 0.5 || next > 3.0) return;
  scale.value = next;
  cancelRenders();
  await nextTick();
  await renderAllPages();
}

async function resetScale() {
  scale.value = 1.1;
  cancelRenders();
  await nextTick();
  await renderAllPages();
}

function cancelRenders() {
  for (const t of renderTasks) {
    try { t.cancel(); } catch { /* no-op */ }
  }
  renderTasks = [];
}

function cleanup() {
  cancelRenders();
  if (pdfDoc?.destroy) pdfDoc.destroy();
  pdfDoc = null;
  totalPages.value = 0;
  pageNumbers.value = [];
}

watch(() => props.src, (val) => {
  if (val) loadPdf();
}, { immediate: true });

onBeforeUnmount(() => cleanup());

defineExpose({ reload: loadPdf });
</script>

<template>
  <div class="pdf-scroll-viewer">
    <div class="pdf-sv-toolbar">
      <span class="pdf-sv-page-info">{{ totalPages ? `共 ${totalPages} 页` : "" }}</span>
      <div class="pdf-sv-zoom">
        <button class="pdf-sv-btn" :disabled="loading || scale <= 0.5" @click="changeScale(-0.1)">
          <Minus :size="15" />
        </button>
        <button class="pdf-sv-btn pdf-sv-scale-label" :disabled="loading" @click="resetScale">
          {{ Math.round(scale * 100) }}%
        </button>
        <button class="pdf-sv-btn" :disabled="loading || scale >= 3.0" @click="changeScale(0.1)">
          <Plus :size="15" />
        </button>
      </div>
    </div>

    <div ref="stageRef" class="pdf-sv-stage">
      <div v-if="loading" class="pdf-sv-loading">
        <div class="pdf-sv-spinner"></div>
        <p>PDF 加载中...</p>
      </div>
      <p v-else-if="errorMsg" class="pdf-sv-error">{{ errorMsg }}</p>
      <template v-else>
        <div
          v-for="pn in pageNumbers"
          :key="pn"
          class="pdf-sv-page"
        >
          <canvas class="pdf-page-canvas"></canvas>
          <span class="pdf-sv-page-label">{{ pn }}</span>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.pdf-scroll-viewer {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-height: 0;
}

.pdf-sv-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 16px;
  border-bottom: 1px solid var(--surface-border, #e2e8f0);
  background: var(--bg, #fff);
  flex-shrink: 0;
}

.pdf-sv-page-info {
  font-size: 0.8rem;
  color: var(--text-secondary, #64748b);
  font-weight: 600;
}

.pdf-sv-zoom {
  display: flex;
  align-items: center;
  gap: 2px;
}

.pdf-sv-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-secondary, #64748b);
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}

.pdf-sv-btn:hover:not(:disabled) {
  background: var(--surface-hover, #f1f5f9);
  color: var(--text, #1e293b);
}

.pdf-sv-btn:disabled {
  opacity: 0.4;
  cursor: default;
}

.pdf-sv-scale-label {
  width: auto;
  padding: 0 6px;
  font-size: 0.8rem;
  font-weight: 600;
  min-width: 48px;
}

.pdf-sv-stage {
  flex: 1;
  overflow: auto;
  background: #e8ecf1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 16px;
  gap: 16px;
  min-height: 0;
}

.pdf-sv-page {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.pdf-page-canvas {
  border-radius: 3px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.12);
  background: white;
}

.pdf-sv-page-label {
  margin-top: 6px;
  font-size: 0.7rem;
  color: #94a3b8;
  font-weight: 500;
}

.pdf-sv-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48px;
  gap: 12px;
  color: var(--text-secondary, #64748b);
  font-size: 0.875rem;
}

.pdf-sv-spinner {
  width: 28px;
  height: 28px;
  border: 3px solid #cbd5e1;
  border-top-color: var(--primary, #6366f1);
  border-radius: 50%;
  animation: pdf-sv-spin 0.8s linear infinite;
}

@keyframes pdf-sv-spin {
  to { transform: rotate(360deg); }
}

.pdf-sv-error {
  color: var(--danger, #ef4444);
  text-align: center;
  padding: 24px;
  font-size: 0.875rem;
}
</style>
