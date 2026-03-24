<script setup lang="ts">
import { BookOpen } from "lucide-vue-next";
import { onBeforeUnmount, ref, watch } from "vue";
import { apiAbsoluteUrl } from "../config/apiBase";

const props = defineProps<{
  literatureId: number;
  /** 有 PDF 时才请求缩略图接口 */
  hasPdf: boolean;
  /** pdf_url 变化时更换 key 或递增以强制刷新 */
  cacheBust?: string | number;
}>();

const blobUrl = ref<string | null>(null);
const loading = ref(false);
const failed = ref(false);

function revoke() {
  if (blobUrl.value?.startsWith("blob:")) {
    URL.revokeObjectURL(blobUrl.value);
  }
  blobUrl.value = null;
}

async function loadThumb() {
  revoke();
  failed.value = false;
  if (!props.hasPdf) return;
  loading.value = true;
  try {
    const token = localStorage.getItem("access_token") || "";
    const res = await fetch(
      apiAbsoluteUrl(`/api/v1/literature/${props.literatureId}/thumbnail`),
      { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );
    if (!res.ok) {
      failed.value = true;
      return;
    }
    const blob = await res.blob();
    blobUrl.value = URL.createObjectURL(blob);
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}

watch(
  () => [props.literatureId, props.hasPdf, props.cacheBust] as const,
  () => {
    void loadThumb();
  },
  { immediate: true }
);

onBeforeUnmount(revoke);
</script>

<template>
  <div class="literature-thumb" aria-hidden="true">
    <img v-if="blobUrl" class="literature-thumb-img" :src="blobUrl" alt="" />
    <div v-else-if="loading" class="literature-thumb-placeholder">…</div>
    <div v-else-if="failed && hasPdf" class="literature-thumb-placeholder literature-thumb-fail" title="缩略图加载失败">
      <BookOpen :size="22" />
    </div>
    <div v-else class="literature-thumb-placeholder">
      <BookOpen :size="22" />
    </div>
  </div>
</template>

<style scoped>
.literature-thumb {
  width: 100px;
  height: 132px;
  flex-shrink: 0;
  border-radius: var(--radius-md, 8px);
  border: 1px solid var(--surface-border, #e2e8f0);
  background: var(--surface, #f8fafc);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.literature-thumb-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: top center;
  display: block;
}

.literature-thumb-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  color: var(--text-tertiary, #94a3b8);
  font-size: 0.75rem;
}

.literature-thumb-fail {
  color: var(--text-secondary, #64748b);
}
</style>
