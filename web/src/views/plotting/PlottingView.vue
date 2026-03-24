<script setup lang="ts">
import { ref } from "vue";
import { generatePlot } from "../../api/modules/plotting";
import { Image, ScatterChart, Sparkles } from "lucide-vue-next";

const prompt = ref("");
const style = ref("paper");
const imageUrl = ref("");
const pending = ref(false);

async function doGenerate() {
  pending.value = true;
  try {
    const data = await generatePlot(prompt.value, style.value);
    imageUrl.value = data.image_url;
  } finally {
    pending.value = false;
  }
}
</script>

<template>
  <section class="page">
    <header class="page-head">
      <h1 class="page-title">科研绘图</h1>
      <p class="page-subtitle">输入学术场景描述，快速生成可用于论文和答辩的视觉素材。</p>
    </header>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-header-left">
          <div class="panel-icon" style="background: #FEF2F2; color: #DC2626;">
            <ScatterChart :size="18" />
          </div>
          <h3 class="panel-title">生成配置</h3>
        </div>
      </div>

      <div class="form-grid">
        <div class="field">
          <label for="plot-prompt">图像描述</label>
          <input id="plot-prompt" v-model="prompt" class="input" placeholder="例如：多智能体系统架构图，包含数据流和训练回路" />
        </div>
        <div class="field">
          <label for="plot-style">风格</label>
          <select id="plot-style" v-model="style" class="select">
            <option value="paper">论文风格</option>
            <option value="poster">海报风格</option>
            <option value="presentation">演示风格</option>
          </select>
        </div>
        <div class="btn-row">
          <button class="btn btn-primary" :disabled="pending || !prompt.trim()" @click="doGenerate">
            <Sparkles :size="14" />
            {{ pending ? "生成中..." : "生成图像" }}
          </button>
        </div>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="panel-header-left">
          <div class="panel-icon" style="background: #EFF6FF; color: #1E40AF;">
            <Image :size="18" />
          </div>
          <h3 class="panel-title">生成结果</h3>
        </div>
      </div>

      <div v-if="imageUrl" class="result-preview">
        <img :src="imageUrl" alt="生成的科研图像" class="result-image" />
        <p class="status" style="margin-top: 8px;">{{ imageUrl }}</p>
      </div>
      <div v-else class="empty-state">
        <Image :size="48" class="empty-state-icon" />
        <h3>尚未生成图像</h3>
        <p>输入描述并点击生成按钮</p>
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

.result-preview {
  border: 1px solid var(--surface-border);
  border-radius: var(--radius-md);
  padding: 16px;
  background: var(--bg);
}

.result-image {
  max-width: 100%;
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-sm);
}
</style>
