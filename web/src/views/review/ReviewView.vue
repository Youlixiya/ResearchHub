<script setup lang="ts">
import { ref } from "vue";
import { submitReview } from "../../api/modules/review";
import { ClipboardCheck, FileText, ScanSearch, Send } from "lucide-vue-next";

const title = ref("");
const content = ref("");
const result = ref<Record<string, unknown> | null>(null);
const pending = ref(false);

async function reviewNow() {
  pending.value = true;
  try {
    result.value = await submitReview(title.value, content.value, "top-tier-conference");
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section class="page">
    <header class="page-head">
      <h1 class="page-title">智能审稿</h1>
      <p class="page-subtitle">按顶会标准生成结构化审稿意见，帮助快速定位论文改进点。</p>
    </header>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-header-left">
          <div class="panel-icon" style="background: #ECFEFF; color: #0891B2;">
            <ScanSearch :size="18" />
          </div>
          <h3 class="panel-title">提交审稿</h3>
        </div>
      </div>

      <div class="form-grid">
        <div class="field">
          <label for="review-title">论文标题</label>
          <input id="review-title" v-model="title" class="input" placeholder="输入论文标题" />
        </div>
        <div class="field">
          <label for="review-content">论文内容</label>
          <textarea id="review-content" v-model="content" class="textarea" rows="9" placeholder="粘贴全文或核心章节内容" />
        </div>
        <div class="btn-row">
          <button class="btn btn-primary" :disabled="pending || !title.trim() || !content.trim()" @click="reviewNow">
            <Send :size="14" />
            {{ pending ? "审稿中..." : "开始审稿" }}
          </button>
        </div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-header-left">
          <div class="panel-icon" style="background: #EFF6FF; color: #1E40AF;">
            <ClipboardCheck :size="18" />
          </div>
          <h3 class="panel-title">审稿结果</h3>
        </div>
      </div>

      <div v-if="result" class="result-wrap">
        <pre class="code-block">{{ JSON.stringify(result, null, 2) }}</pre>
      </div>
      <div v-else class="empty-state">
        <FileText :size="48" class="empty-state-icon" />
        <h3>等待提交审稿</h3>
        <p>输入论文信息并点击开始审稿</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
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

.form-grid {
  display: grid;
  gap: 16px;
}

.result-wrap {
  border-radius: var(--radius-md);
  overflow: hidden;
}
</style>
